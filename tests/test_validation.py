#!/usr/bin/env python3
"""
AegisMed Triage — Comprehensive Validation, Schema, Manifest & Tool Test Suite
"""

import json
import os
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for rel_dir in ("src", "tools"):
    abs_dir = os.path.join(REPO_ROOT, rel_dir)
    if abs_dir not in sys.path:
        sys.path.insert(0, abs_dir)

from aegismed_triage.cli import main as cli_main  # noqa: E402
from aegismed_triage.manifest import verify_manifest, write_manifest  # noqa: E402
from aegismed_triage.schema import validate_repository_schemas  # noqa: E402
from deduplicate import check_duplicates, compute_dhash, compute_sha256, hamming_distance  # noqa: E402
from inspect_image import update_task_qa  # noqa: E402
from validate_task import (  # noqa: E402
    VALID_DOMAINS,
    check_csv_sync,
    sync_tasks_csv,
    validate_context_note,
    validate_dataset,
    validate_domain,
    validate_image_file,
    validate_task_entry,
)


def _create_natural_image(path: str, size=(320, 320), fmt: str = "PNG") -> None:
    """Creates a smooth, natural-like textured gradient image that passes photo quality checks."""
    img = Image.new("RGB", size)
    pixels = img.load()
    w, h = size
    for y in range(h):
        for x in range(w):
            tex = ((x * 7 + y * 13) % 19) - 9
            r = max(0, min(255, int(80 + 120 * (x / w)) + tex))
            g = max(0, min(255, int(70 + 110 * (y / h)) + tex))
            b = max(0, min(255, int(90 + 90 * ((x + y) / (w + h))) + tex))
            pixels[x, y] = (r, g, b)
    img.save(path, format=fmt)


class TestDomainValidation(unittest.TestCase):
    def test_valid_pdf_domains(self):
        """All 5 exact canonical clinical domain strings must pass."""
        expected_domains = [
            "Wound Triage",
            "Skin Lesion Screening",
            "Burn Classification",
            "Rash Identification",
            "Red-Eye Triage",
        ]
        self.assertEqual(VALID_DOMAINS, expected_domains)
        for domain in expected_domains:
            ok, msg = validate_domain(domain)
            self.assertTrue(ok, f"Domain '{domain}' should be valid, but failed: {msg}")

    def test_invalid_domains(self):
        """Invalid, misspelled, or lowercase domains must fail."""
        invalid = [
            "wound triage",
            "Wound Care",
            "Dermatology",
            "Eye",
            "Red Eye Triage",
            "General Health",
            "",
            None,
        ]
        for domain in invalid:
            ok, _ = validate_domain(domain)
            self.assertFalse(ok, f"Domain '{domain}' should fail, but passed.")


class TestContextNoteValidation(unittest.TestCase):
    def test_pdf_worked_examples_pass(self):
        """The 10 official worked examples must all pass."""
        worked_examples = [
            "This is a diabetic foot ulcer.",
            "This is a superficial abrasion.",
            "This is melanoma.",
            "This is a benign mole.",
            "This is a partial-thickness burn on the palm.",
            "This is a sunburn (superficial burn).",
            "This is hand-foot-and-mouth disease.",
            "This is poison ivy (allergic contact dermatitis).",
            "This is bacterial conjunctivitis.",
            "This is a subconjunctival hemorrhage.",
        ]
        for note in worked_examples:
            ok, flags = validate_context_note(note)
            self.assertTrue(ok, f"Example '{note}' failed validation: {flags}")

    def test_disposition_and_advice_fails(self):
        """Context notes containing disposition, urgency, or treatment advice must fail."""
        failing_notes = [
            "This is a burn that requires emergency treatment.",
            "This looks like a serious infected wound and needs antibiotics.",
            "This is a wound that needs stitches immediately.",
            "This is a deep burn that should be sent to a burn center.",
            "This is an eye irritation suitable for home care.",
            "Call 911 for this wound.",
            "See a doctor for this rash.",
            "Requires immediate biopsy.",
            "Apply OTC hydrocortisone cream.",
        ]
        for note in failing_notes:
            ok, flags = validate_context_note(note)
            self.assertFalse(ok, f"Note '{note}' should have failed disposition check.")
            self.assertTrue(any("management/disposition" in f.lower() for f in flags))

    def test_multi_sentence_and_multiline_notes_fail(self):
        """Notes with multiple sentences (any casing) or multiple lines must fail."""
        multi_sentence = (
            "This is a deep partial-thickness burn on the palm that is extremely painful. "
            "It will likely need referral to a burn center for proper treatment."
        )
        ok, flags = validate_context_note(multi_sentence)
        self.assertFalse(ok)
        self.assertTrue(any("multiple sentences" in f.lower() for f in flags))

        ok_lower, flags_lower = validate_context_note("This is a burn. it is painful.")
        self.assertFalse(ok_lower)
        self.assertTrue(any("multiple sentences" in f.lower() for f in flags_lower))

        ok_multiline, flags_multiline = validate_context_note("This is a burn.\nSecond line.")
        self.assertFalse(ok_multiline)
        self.assertTrue(any("multiple lines" in f.lower() for f in flags_multiline))

        ok_decimal, flags_decimal = validate_context_note("This is a 2.5 cm superficial abrasion.")
        self.assertTrue(ok_decimal, f"Decimal in note caused false split: {flags_decimal}")

        ok_abbr, flags_abbr = validate_context_note("This is dermatitis (e.g. contact dermatitis).")
        self.assertTrue(ok_abbr, f"Abbreviation in note caused false split: {flags_abbr}")

    def test_vague_notes_flagged(self):
        """Vague descriptions including 'This is a <noun>.' must raise a warning flag."""
        vague_examples = ["Red eye.", "Rash", "Wound.", "Burn", "This is a rash.", "This is a burn."]
        for note in vague_examples:
            ok, flags = validate_context_note(note)
            self.assertFalse(ok)
            self.assertTrue(
                any("too vague" in f.lower() for f in flags),
                f"Vague note '{note}' was not flagged.",
            )


class TestImageValidationAndDeduplication(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.test_img_path = os.path.join(self.tmp_dir.name, "test_single_img.png")
        self.test_multi_img_path = os.path.join(self.tmp_dir.name, "test_multi_img.gif")

        _create_natural_image(self.test_img_path, size=(300, 300))
        img1 = Image.new("RGB", (100, 100), color=(255, 0, 0))
        img2 = Image.new("RGB", (100, 100), color=(0, 255, 0))
        img1.save(self.test_multi_img_path, save_all=True, append_images=[img2], duration=100, loop=0)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_valid_image(self):
        ok, flags, info = validate_image_file(self.test_img_path)
        self.assertTrue(ok, f"Valid image failed: {flags}")
        self.assertEqual(info["size"], (300, 300))

    def test_multi_frame_image_fails(self):
        ok, flags, _ = validate_image_file(self.test_multi_img_path)
        self.assertFalse(ok)
        self.assertTrue(any("multiple frames" in f.lower() for f in flags))

    def test_missing_empty_and_corrupt_images_rejected(self):
        ok, flags, _ = validate_image_file(os.path.join(self.tmp_dir.name, "non_existent.jpg"))
        self.assertFalse(ok)
        self.assertTrue(any("not found" in f.lower() for f in flags))

        empty_path = os.path.join(self.tmp_dir.name, "empty.jpg")
        with open(empty_path, "wb"):
            pass
        res_empty = validate_task_entry(
            {
                "task_id": "T-EMPTY",
                "domain": "Wound Triage",
                "image_path": empty_path,
                "image_context": "This is a superficial abrasion.",
                "source_url": "https://example.org",
                "qa_status": "approved",
                "reviewer_notes": "ok",
            }
        )
        self.assertFalse(res_empty["is_valid"])
        self.assertEqual(res_empty["computed_status"], "rejected")

        corrupt_path = os.path.join(self.tmp_dir.name, "corrupt.jpg")
        with open(corrupt_path, "wb") as f:
            f.write(b"not a real jpeg")
        res_corrupt = validate_task_entry(
            {
                "task_id": "T-CORRUPT",
                "domain": "Wound Triage",
                "image_path": corrupt_path,
                "image_context": "This is a superficial abrasion.",
                "source_url": "https://example.org",
            }
        )
        self.assertFalse(res_corrupt["is_valid"])
        self.assertEqual(res_corrupt["computed_status"], "rejected")

    def test_unsupported_format_cutout_and_gps_rejected(self):
        bmp_path = os.path.join(self.tmp_dir.name, "sample.bmp")
        Image.new("RGB", (300, 300), color=(90, 90, 90)).save(bmp_path, format="BMP")
        res_bmp = validate_task_entry(
            {
                "task_id": "T-BMP",
                "domain": "Wound Triage",
                "image_path": bmp_path,
                "image_context": "This is a superficial abrasion.",
                "source_url": "https://example.org",
            }
        )
        self.assertFalse(res_bmp["is_valid"])
        self.assertEqual(res_bmp["computed_status"], "rejected")

        cutout_path = os.path.join(self.tmp_dir.name, "cutout.png")
        cutout = Image.new("RGB", (400, 400), color=(170, 150, 140))
        draw = ImageDraw.Draw(cutout)
        draw.rectangle([100, 100, 300, 300], fill=(180, 40, 40), outline=(40, 10, 10), width=4)
        cutout.save(cutout_path)
        res_cutout = validate_task_entry(
            {
                "task_id": "T-CUTOUT",
                "domain": "Burn Classification",
                "image_path": cutout_path,
                "image_context": "This is a partial-thickness burn.",
                "source_url": "https://example.org",
            }
        )
        self.assertFalse(res_cutout["is_valid"])
        self.assertEqual(res_cutout["computed_status"], "rejected")

        gps_path = os.path.join(self.tmp_dir.name, "with_gps.jpg")
        _create_natural_image(gps_path, size=(300, 300), fmt="JPEG")
        exif = Image.Exif()
        exif[0x8825] = {2: (40.0, 51.0, 0.0), 4: (72.0, 56.0, 0.0)}
        with Image.open(gps_path) as gps_img:
            gps_img.save(gps_path, format="JPEG", exif=exif)
        res_gps = validate_task_entry(
            {
                "task_id": "T-GPS",
                "domain": "Wound Triage",
                "image_path": gps_path,
                "image_context": "This is a superficial abrasion.",
                "source_url": "https://example.org",
            }
        )
        self.assertFalse(res_gps["is_valid"])
        self.assertEqual(res_gps["computed_status"], "rejected")

    def test_blank_solid_image_path_traversal_and_exif_pii_rejected(self):
        blank_path = os.path.join(self.tmp_dir.name, "blank.png")
        Image.new("RGB", (300, 300), color=(120, 150, 180)).save(blank_path)
        res_blank = validate_task_entry(
            {
                "task_id": "T-BLANK",
                "domain": "Wound Triage",
                "image_path": blank_path,
                "image_context": "This is a superficial abrasion.",
                "source_url": "https://example.org",
            }
        )
        self.assertFalse(res_blank["is_valid"])
        self.assertEqual(res_blank["computed_status"], "rejected")
        self.assertTrue(any("near-zero visual variance" in e.lower() for e in res_blank["blocking_errors"]))

        res_traversal = validate_task_entry(
            {
                "task_id": "T-TRAV",
                "domain": "Wound Triage",
                "image_path": "../../etc/passwd",
                "image_context": "This is a superficial abrasion.",
                "source_url": "https://example.org",
            },
            base_dir=self.tmp_dir.name,
        )
        self.assertFalse(res_traversal["is_valid"])
        self.assertTrue(any("escapes base directory" in e.lower() for e in res_traversal["blocking_errors"]))

        pii_path = os.path.join(self.tmp_dir.name, "with_artist.jpg")
        _create_natural_image(pii_path, size=(300, 300), fmt="JPEG")
        exif = Image.Exif()
        exif[0x013B] = "Dr. Jane Doe"
        with Image.open(pii_path) as pii_img:
            pii_img.save(pii_path, format="JPEG", exif=exif)
        res_pii = validate_task_entry(
            {
                "task_id": "T-PII",
                "domain": "Wound Triage",
                "image_path": pii_path,
                "image_context": "This is a superficial abrasion.",
                "source_url": "https://example.org",
            }
        )
        self.assertFalse(res_pii["is_valid"])
        self.assertTrue(any("exif pii tags" in e.lower() for e in res_pii["blocking_errors"]))

    def test_deduplication_exact_hamming_and_rotations(self):
        sha1 = compute_sha256(self.test_img_path)
        sha2 = compute_sha256(self.test_img_path)
        self.assertEqual(sha1, sha2)

        dh1 = compute_dhash(self.test_img_path)
        dh2 = compute_dhash(self.test_img_path)
        self.assertEqual(hamming_distance(dh1, dh2), 0)

        dedup_dir = os.path.join(self.tmp_dir.name, "dedup_case")
        os.makedirs(dedup_dir, exist_ok=True)
        orig_path = os.path.join(dedup_dir, "orig.png")
        rot_path = os.path.join(dedup_dir, "rot90.png")
        _create_natural_image(orig_path)
        with Image.open(orig_path) as im:
            im.transpose(Image.Transpose.ROTATE_90).save(rot_path)

        report = check_duplicates(dedup_dir, threshold=6)
        self.assertEqual(len(report["exact_duplicates"]), 0)
        self.assertEqual(len(report["near_duplicates"]), 1)

        corrupt_a = os.path.join(dedup_dir, "bad_a.jpg")
        corrupt_b = os.path.join(dedup_dir, "bad_b.jpg")
        with open(corrupt_a, "wb") as fa, open(corrupt_b, "wb") as fb:
            fa.write(b"bad1")
            fb.write(b"bad2")
        report_bad = check_duplicates(dedup_dir, threshold=6)
        self.assertEqual(len(report_bad["unreadable_files"]), 2)
        self.assertEqual(len(report_bad["near_duplicates"]), 1)


class TestHumanQAGateAndEnterpriseIntegrity(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_task_status_transitions(self):
        """A task cannot be approved unless reviewer_notes are recorded and validation passes."""
        img_path = os.path.join(self.tmp_dir.name, "valid.png")
        _create_natural_image(img_path, size=(300, 300))

        test_task = {
            "task_id": "TEST-01",
            "domain": "Wound Triage",
            "image_path": img_path,
            "image_context": "This is a superficial abrasion.",
            "source_url": "https://example.org",
            "qa_status": "pending",
            "reviewer_notes": "",
        }

        res = validate_task_entry(test_task)
        self.assertEqual(res["computed_status"], "needs_review")

        test_task["qa_status"] = "approved"
        test_task["reviewer_notes"] = "Clinically verified from source case study. No PII."
        res = validate_task_entry(test_task)
        self.assertEqual(res["computed_status"], "approved")

    def test_inspect_image_blocks_invalid_approval_and_syncs_csv(self):
        meta_dir = os.path.join(self.tmp_dir.name, "metadata")
        os.makedirs(meta_dir, exist_ok=True)
        good_img = os.path.join(self.tmp_dir.name, "good.png")
        _create_natural_image(good_img, size=(300, 300))

        tasks_file = os.path.join(meta_dir, "tasks.json")
        tasks = [
            {
                "task_id": "T-BAD",
                "image_path": os.path.join(self.tmp_dir.name, "missing.jpg"),
                "domain": "Wound Triage",
                "image_context": "This is a superficial abrasion.",
                "source_url": "https://example.org",
                "license": "Public domain",
                "qa_status": "pending",
                "qa_flags": [],
                "reviewer_notes": "",
            },
            {
                "task_id": "T-GOOD",
                "image_path": good_img,
                "domain": "Wound Triage",
                "image_context": "This is a superficial abrasion.",
                "source_url": "https://example.org",
                "license": "Public domain",
                "qa_status": "pending",
                "qa_flags": [],
                "reviewer_notes": "",
            },
        ]
        with open(tasks_file, "w", encoding="utf-8") as f:
            json.dump(tasks, f)
        sync_tasks_csv(tasks, os.path.join(meta_dir, "tasks.csv"))

        rc_bad = update_task_qa(
            "T-BAD", "approved", "Trying invalid approve", tasks_file, base_dir=self.tmp_dir.name
        )
        self.assertEqual(rc_bad, 1)

        rc_good = update_task_qa(
            "T-GOOD", "approved", "Verified cleanly.", tasks_file, base_dir=self.tmp_dir.name
        )
        self.assertEqual(rc_good, 0)

        with open(tasks_file, "r", encoding="utf-8") as f:
            updated = json.load(f)
        csv_errs = check_csv_sync(updated, os.path.join(meta_dir, "tasks.csv"), base_dir=self.tmp_dir.name)
        self.assertEqual(csv_errs, [])

    def test_csv_formula_injection_sanitized(self):
        import csv

        csv_path = os.path.join(self.tmp_dir.name, "formula.csv")
        img_path = os.path.join(self.tmp_dir.name, "ok.png")
        _create_natural_image(img_path, size=(300, 300))
        tasks = [
            {
                "task_id": "PT-9999",
                "domain": "Wound Triage",
                "image_path": img_path,
                "image_context": "This is a superficial abrasion.",
                "source_url": "https://example.org",
                "license": "Public domain",
                "qa_status": "approved",
                "qa_flags": [],
                "reviewer_notes": "=CMD('calc')",
            }
        ]
        sync_tasks_csv(tasks, csv_path)
        with open(csv_path, "r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(rows[0]["reviewer_notes"], "'=CMD('calc')")
        self.assertEqual(check_csv_sync(tasks, csv_path, base_dir=self.tmp_dir.name), [])

    def test_duplicate_task_ids_and_paths_detected(self):
        img_path = os.path.join(self.tmp_dir.name, "shared.png")
        _create_natural_image(img_path, size=(300, 300))
        tasks = [
            {
                "task_id": "DUP-1",
                "domain": "Wound Triage",
                "image_path": img_path,
                "image_context": "This is a superficial abrasion.",
                "source_url": "https://example.org",
            },
            {
                "task_id": "DUP-1",
                "domain": "Wound Triage",
                "image_path": img_path,
                "image_context": "This is a lower-leg laceration.",
                "source_url": "https://example.org",
            },
        ]
        results = validate_dataset(tasks)
        self.assertEqual(results[1]["computed_status"], "rejected")
        self.assertTrue(any("duplicate task_id" in e.lower() for e in results[1]["blocking_errors"]))
        self.assertTrue(any("duplicate image_path" in e.lower() for e in results[1]["blocking_errors"]))

    def test_manifest_tamper_detection(self):
        ds_dir = os.path.join(self.tmp_dir.name, "datasets")
        os.makedirs(ds_dir, exist_ok=True)
        img = os.path.join(ds_dir, "PT-0001.png")
        Image.new("RGB", (300, 300), color=(90, 120, 150)).save(img)

        write_manifest(base_dir=self.tmp_dir.name)
        ok, errs = verify_manifest(base_dir=self.tmp_dir.name)
        self.assertTrue(ok, f"Expected manifest verification to pass: {errs}")

        Image.new("RGB", (300, 300), color=(10, 20, 30)).save(img)
        ok_tamper, errs_tamper = verify_manifest(base_dir=self.tmp_dir.name)
        self.assertFalse(ok_tamper)
        self.assertTrue(any("checksum mismatch" in e.lower() for e in errs_tamper))

        ok_trav, errs_trav = verify_manifest(base_dir=self.tmp_dir.name, manifest_rel="../outside.sha256")
        self.assertFalse(ok_trav)
        self.assertTrue(any("escapes base directory" in e.lower() for e in errs_trav))

    def test_live_repository_dataset_schemas_and_cli(self):
        """Live registry, schemas, CSV parity, and unified CLI must all pass cleanly."""
        tasks_path = os.path.join(REPO_ROOT, "metadata", "tasks.json")
        csv_path = os.path.join(REPO_ROOT, "metadata", "tasks.csv")
        with open(tasks_path, "r", encoding="utf-8") as f:
            tasks = json.load(f)

        results = validate_dataset(tasks, base_dir=REPO_ROOT)
        self.assertEqual(len(results), 20)
        for res in results:
            self.assertEqual(
                res["computed_status"],
                "approved",
                f"Task {res['task_id']} failed live validation: "
                f"{res['blocking_errors']} / {res['warning_flags']}",
            )
        self.assertEqual(check_csv_sync(tasks, csv_path, base_dir=REPO_ROOT), [])
        self.assertEqual(validate_repository_schemas(base_dir=REPO_ROOT), [])
        self.assertEqual(cli_main(["schema-check", "--base-dir", REPO_ROOT]), 0)


if __name__ == "__main__":
    unittest.main()
