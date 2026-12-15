#!/usr/bin/env python3
"""
Project Aid — Task Validation Tool
Validates tasks against the PDF specifications and internal QA criteria.

PDF Rules (Source of Truth):
1. Domain: Strictly one of the 5 allowed domains.
2. Image: Real, single photo (JPEG/PNG/WEBP), no edits/cutouts, no multi-panel grids,
   no watermarks, no PII (including EXIF GPS coordinates).
3. Image Context Note: <= 1 short sentence naming what the image shows.
   NO disposition, advice, or clinical reasoning.
"""

import argparse
import csv
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple
from PIL import ExifTags, Image, ImageFilter, ImageStat

VALID_DOMAINS = [
    "Wound Triage",
    "Skin Lesion Screening",
    "Burn Classification",
    "Rash Identification",
    "Red-Eye Triage",
]

ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}

# Keywords indicating disposition, clinical management, or treatment advice (prohibited in Phase 1 notes)
DISPOSITION_PATTERNS = [
    r"\bemergency\b",
    r"\ber\b",
    r"\bed\b",
    r"\burgent\b",
    r"\burgency\b",
    r"\bimmediately\b",
    r"\bimmediate\b",
    r"\breferral\b",
    r"\brefer\b",
    r"\bhospital\b",
    r"\bclinic\b",
    r"\btreatment\b",
    r"\btreat\b",
    r"\bantibiotic[s]?\b",
    r"\bantiviral[s]?\b",
    r"\bantihistamine[s]?\b",
    r"\bsteroid[s]?\b",
    r"\bhydrocortisone\b",
    r"\bointment\b",
    r"\bcream\b",
    r"\bmedication\b",
    r"\bprescription\b",
    r"\botc\b",
    r"\bover-the-counter\b",
    r"\bbiopsy\b",
    r"\bexcision\b",
    r"\bsuture[s]?\b",
    r"\bstitches\b",
    r"\bhome\s+care\b",
    r"\bself-care\b",
    r"\bself-monitoring\b",
    r"\breassurance\b",
    r"\bfollow[\s-]+up\b",
    r"\bneeds\b",
    r"\brequires\b",
    r"\bshould\s+be\b",
    r"\bmust\s+be\b",
    r"\bcall\s+911\b",
    r"\bsee\s+(?:a|an|your|the)\s+(?:doctor|physician|clinician|dermatologist|ophthalmologist|nurse)\b",
    r"\bburn\s+center\b",
    r"\bcare\s+plan\b",
    r"\bmonitor\b",
    r"\bapply\b",
]

# Labels that are too vague to adequately identify the clinical subject
VAGUE_PATTERNS = [
    r"^(?:this\s+is\s+(?:a|an)\s+)?red[\s-]+eye\.?$",
    r"^(?:this\s+is\s+(?:a|an)\s+)?rash\.?$",
    r"^(?:this\s+is\s+(?:a|an)\s+)?wound\.?$",
    r"^(?:this\s+is\s+(?:a|an)\s+)?burn\.?$",
    r"^(?:this\s+is\s+(?:a|an)\s+)?skin\s+lesion\.?$",
    r"^(?:this\s+is\s+(?:a|an)\s+)?lesion\.?$",
    r"^(?:this\s+is\s+(?:a|an)\s+)?skin\.?$",
    r"^(?:this\s+is\s+(?:a|an)\s+)?eye\.?$",
]

CSV_FIELDNAMES = [
    "task_id",
    "domain",
    "image_path",
    "image_context",
    "source_url",
    "license",
    "qa_status",
    "qa_flags",
    "reviewer_notes",
]

MIN_IMAGE_DIMENSION = 250
MAX_ASPECT_RATIO = 4.0
MIN_SCENE_STDDEV = 10.0
CUTOUT_BORDER_FLAT_PCT = 45.0
MIN_SHARPNESS_LAP_VAR = 20.0
MAX_SHARPNESS_LAP_VAR = 1500.0


def validate_domain(domain: str) -> Tuple[bool, str]:
    """Validates that the domain matches one of the five canonical PDF domains."""
    if not domain or not isinstance(domain, str):
        return False, "Domain is missing or not a string."
    if domain not in VALID_DOMAINS:
        return False, f"Invalid domain '{domain}'. Must be one of: {VALID_DOMAINS}"
    return True, ""


def validate_context_note(note: str) -> Tuple[bool, List[str]]:
    """
    Validates that the image context note meets PDF requirements:
    - Terse: <= 1 short sentence on a single line.
    - Names the subject only.
    - No triage advice, disposition, or reasoning.
    """
    flags: List[str] = []
    if not note or not isinstance(note, str) or not note.strip():
        return False, ["Context note is empty or missing."]

    clean_note = note.strip()
    if "\n" in clean_note or "\r" in clean_note:
        flags.append("Context note contains multiple lines; must be a single short sentence.")

    words = clean_note.split()
    if len(words) > 16:
        flags.append(f"Context note is too long ({len(words)} words). Aim for a few words (<= 15 words).")

    sentence_segments = [s for s in re.split(r"[.!?]+(?:\s+|$)", clean_note) if s.strip()]
    if len(sentence_segments) > 1:
        flags.append(
            f"Contains multiple sentences ({len(sentence_segments)} found). Must be at most 1 short sentence."
        )

    lower_note = clean_note.lower()
    for pattern in DISPOSITION_PATTERNS:
        match = re.search(pattern, lower_note)
        if match:
            flags.append(
                f"Prohibited management/disposition term detected: '{match.group(0)}'. "
                "Phase 1 notes must name the subject only."
            )

    for pattern in VAGUE_PATTERNS:
        if re.match(pattern, lower_note):
            flags.append(f"Note '{clean_note}' may be too vague to identify the clinical subject adequately.")
            break

    return len(flags) == 0, flags


def _compute_border_flatness(rgb_img: Image.Image) -> float:
    """Returns the max percentage of perimeter pixels matching any corner pixel within small tolerance."""
    w, h = rgb_img.size
    corners = [
        rgb_img.getpixel((0, 0)),
        rgb_img.getpixel((w - 1, 0)),
        rgb_img.getpixel((0, h - 1)),
        rgb_img.getpixel((w - 1, h - 1)),
    ]
    step_x = max(1, w // 50)
    step_y = max(1, h // 50)
    border_pts = (
        [(x, 0) for x in range(0, w, step_x)]
        + [(0, y) for y in range(0, h, step_y)]
        + [(x, h - 1) for x in range(0, w, step_x)]
        + [(w - 1, y) for y in range(0, h, step_y)]
    )
    if not border_pts:
        return 0.0
    max_flat = 0.0
    for corner in corners:
        same_count = sum(
            1
            for pt in border_pts
            if sum(abs(a - b) for a, b in zip(rgb_img.getpixel(pt), corner)) <= 6
        )
        max_flat = max(max_flat, 100.0 * same_count / len(border_pts))
    return max_flat


def _inspect_exif_metadata(img: Image.Image) -> Dict[str, Any]:
    """Extracts privacy-relevant EXIF fields (GPS coordinates and editing software)."""
    exif = img.getexif()
    if not exif:
        return {"has_gps_coords": False, "software": ""}

    has_gps_coords = False
    if 0x8825 in exif:
        try:
            gps_ifd = exif.get_ifd(0x8825)
            # Tag 2 = GPSLatitude, Tag 4 = GPSLongitude
            has_gps_coords = 2 in gps_ifd or 4 in gps_ifd
        except Exception:
            has_gps_coords = False

    software = str(exif.get(0x0131, "") or "").strip()
    return {"has_gps_coords": has_gps_coords, "software": software}


def validate_image_file(image_path: str, base_dir: str = ".") -> Tuple[bool, List[str], Dict[str, Any]]:
    """
    Validates the image file physically and technically:
    - Exists, non-empty, valid image payload in JPEG, PNG, or WEBP format.
    - Single frame (rejects animations / multi-page TIFFs).
    - Minimum dimensions, non-extreme aspect ratio.
    - Flags suspected cutouts, blur/heavy compression, excessive sharpening, and EXIF GPS PII.
    """
    flags: List[str] = []
    info: Dict[str, Any] = {}

    if not image_path or not isinstance(image_path, str):
        return False, ["Image path is missing or invalid."], info

    full_path = os.path.join(base_dir, image_path) if not os.path.isabs(image_path) else image_path

    if not os.path.exists(full_path):
        return False, [f"Image file not found: {image_path}"], info

    if os.path.getsize(full_path) == 0:
        return False, ["Image file is 0 bytes (corrupt or empty)."], info

    try:
        with Image.open(full_path) as img:
            img_format = img.format
            img_size = img.size
            img_mode = img.mode
            n_frames = getattr(img, "n_frames", 1)
            is_animated = getattr(img, "is_animated", False)

            info["format"] = img_format
            info["size"] = img_size
            info["mode"] = img_mode

            if img_format not in ALLOWED_IMAGE_FORMATS:
                flags.append(
                    f"Unsupported image format '{img_format}'. Must be one of {sorted(ALLOWED_IMAGE_FORMATS)}."
                )

            if n_frames > 1 or is_animated:
                flags.append(f"Image has multiple frames ({n_frames}). Each task must be one single photograph.")

            width, height = img_size
            if width <= 0 or height <= 0:
                flags.append("Image has invalid zero dimensions.")
                return False, flags, info

            # Force pixel decoding to catch truncated or corrupt images
            img.load()

            if width < MIN_IMAGE_DIMENSION or height < MIN_IMAGE_DIMENSION:
                flags.append(
                    f"Image dimensions ({width}x{height}) may be too low-resolution for clinical triage assessment."
                )

            aspect_ratio = max(width / height, height / width)
            if aspect_ratio > MAX_ASPECT_RATIO:
                flags.append(
                    f"Extreme aspect ratio ({aspect_ratio:.2f}:1). Verify image is not a panoramic banner or partial crop."
                )

            exif_meta = _inspect_exif_metadata(img)
            info["has_gps_coords"] = exif_meta["has_gps_coords"]
            if exif_meta["software"]:
                info["software"] = exif_meta["software"]
            if exif_meta["has_gps_coords"]:
                flags.append("Embedded EXIF GPS coordinates detected (PII privacy risk). Strip GPS metadata.")

            gray = img.convert("L")
            gray_std = ImageStat.Stat(gray).stddev[0]
            lap = gray.filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], 1, 128))
            lap_var = ImageStat.Stat(lap).var[0]
            border_flat_pct = _compute_border_flatness(img.convert("RGB"))

            info["sharpness_var"] = round(lap_var, 1)
            info["border_flat_pct"] = round(border_flat_pct, 1)

            # Skip texture/cutout checks on flat synthetic canvases (gray_std <= MIN_SCENE_STDDEV)
            if gray_std > MIN_SCENE_STDDEV:
                if border_flat_pct >= CUTOUT_BORDER_FLAT_PCT:
                    flags.append(
                        f"Suspected edited/cutout background ({border_flat_pct:.1f}% uniform border). "
                        "Images must be unaltered photographs."
                    )
                if lap_var < MIN_SHARPNESS_LAP_VAR:
                    flags.append(
                        f"Image appears blurry or heavily compressed (sharpness variance {lap_var:.1f} < {MIN_SHARPNESS_LAP_VAR})."
                    )
                elif lap_var > MAX_SHARPNESS_LAP_VAR:
                    flags.append(
                        f"Excessive digital sharpening or noise artifacts detected (sharpness variance {lap_var:.1f})."
                    )

    except Exception as e:
        return False, [f"Failed to open image file: {str(e)}"], info

    return len(flags) == 0, flags, info


def _is_blocking_note_flag(flag: str) -> bool:
    lower = flag.lower()
    return (
        "empty" in lower
        or "multiple lines" in lower
        or "multiple sentences" in lower
        or "prohibited management" in lower
    )


def _is_blocking_image_flag(flag: str) -> bool:
    lower = flag.lower()
    blocking_markers = (
        "missing",
        "not found",
        "0 bytes",
        "failed to open",
        "unsupported image format",
        "invalid zero dimensions",
        "multiple frames",
        "edited/cutout background",
        "blurry or heavily compressed",
        "gps coordinates",
    )
    return any(marker in lower for marker in blocking_markers)


def validate_task_entry(task: Dict[str, Any], base_dir: str = ".") -> Dict[str, Any]:
    """Validates a complete task record against PDF rules and internal QA fields."""
    task_id = task.get("task_id", "UNKNOWN")
    domain = task.get("domain", "")
    image_path = task.get("image_path", "")
    context_note = task.get("image_context", "")

    blocking_errors: List[str] = []
    warning_flags: List[str] = []

    domain_ok, domain_err = validate_domain(domain)
    if not domain_ok:
        blocking_errors.append(domain_err)

    _, note_flags = validate_context_note(context_note)
    for flag in note_flags:
        if _is_blocking_note_flag(flag):
            blocking_errors.append(flag)
        else:
            warning_flags.append(flag)

    _, img_flags, img_info = validate_image_file(image_path, base_dir=base_dir)
    for flag in img_flags:
        if _is_blocking_image_flag(flag):
            blocking_errors.append(flag)
        else:
            warning_flags.append(flag)

    source_url = task.get("source_url", "")
    if not source_url:
        warning_flags.append("Missing source_url. All images must have traceable provenance.")

    current_status = task.get("qa_status", "pending")
    if blocking_errors:
        computed_status = "rejected"
    elif warning_flags:
        computed_status = "needs_review"
    elif current_status == "approved" and task.get("reviewer_notes"):
        computed_status = "approved"
    elif current_status == "rejected":
        computed_status = "rejected"
    else:
        computed_status = "needs_review"

    return {
        "task_id": task_id,
        "is_valid": len(blocking_errors) == 0,
        "computed_status": computed_status,
        "current_status": current_status,
        "blocking_errors": blocking_errors,
        "warning_flags": warning_flags,
        "image_info": img_info,
    }


def filter_active_tasks(tasks: List[Dict[str, Any]], base_dir: str = ".") -> List[Dict[str, Any]]:
    """Filters out documentation placeholder rows that have no backing image."""
    active = []
    for task in tasks:
        if task.get("_schema_note") and not os.path.exists(os.path.join(base_dir, task.get("image_path", ""))):
            continue
        active.append(task)
    return active


def validate_dataset(tasks: List[Dict[str, Any]], base_dir: str = ".") -> List[Dict[str, Any]]:
    """Validates all active tasks and checks cross-task uniqueness (task_id and image_path)."""
    active_tasks = filter_active_tasks(tasks, base_dir=base_dir)
    seen_ids: Dict[str, int] = {}
    seen_paths: Dict[str, str] = {}
    results: List[Dict[str, Any]] = []

    for task in active_tasks:
        res = validate_task_entry(task, base_dir=base_dir)
        tid = res["task_id"]
        norm_path = os.path.normpath(task.get("image_path", "")) if task.get("image_path") else ""

        seen_ids[tid] = seen_ids.get(tid, 0) + 1
        if seen_ids[tid] > 1:
            res["blocking_errors"].append(f"Duplicate task_id '{tid}' in tasks registry.")

        if norm_path:
            if norm_path in seen_paths:
                res["blocking_errors"].append(
                    f"Duplicate image_path '{norm_path}' already used by task '{seen_paths[norm_path]}'."
                )
            else:
                seen_paths[norm_path] = tid

        if res["blocking_errors"]:
            res["is_valid"] = False
            res["computed_status"] = "rejected"

        results.append(res)

    return results


def sync_tasks_csv(tasks: List[Dict[str, Any]], csv_path: str) -> None:
    """Writes tasks.csv so it stays synchronized with tasks.json."""
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        for task in tasks:
            if task.get("_schema_note"):
                continue
            flags = task.get("qa_flags", [])
            flags_str = "; ".join(flags) if isinstance(flags, list) else str(flags or "")
            writer.writerow(
                {
                    "task_id": task.get("task_id", ""),
                    "domain": task.get("domain", ""),
                    "image_path": task.get("image_path", ""),
                    "image_context": task.get("image_context", ""),
                    "source_url": task.get("source_url", ""),
                    "license": task.get("license", ""),
                    "qa_status": task.get("qa_status", "pending"),
                    "qa_flags": flags_str,
                    "reviewer_notes": task.get("reviewer_notes", ""),
                }
            )


def build_phase1_payload(
    tasks: List[Dict[str, Any]], results: List[Dict[str, Any]], base_dir: str = "."
) -> List[Dict[str, str]]:
    """Builds the clean 3-field Phase 1 submission payload for approved valid tasks only."""
    active_tasks = filter_active_tasks(tasks, base_dir=base_dir)
    payload: List[Dict[str, str]] = []
    for task, res in zip(active_tasks, results):
        if res["computed_status"] == "approved":
            payload.append(
                {
                    "domain": task["domain"],
                    "image_path": task["image_path"],
                    "image_context": task["image_context"],
                }
            )
    return payload


def check_csv_sync(tasks: List[Dict[str, Any]], csv_path: str, base_dir: str = ".") -> List[str]:
    """Checks whether tasks.csv matches active tasks in tasks.json."""
    if not os.path.exists(csv_path):
        return [f"Missing CSV export: {csv_path}"]

    active = filter_active_tasks(tasks, base_dir=base_dir)
    with open(csv_path, "r", newline="", encoding="utf-8") as f:
        csv_rows = list(csv.DictReader(f))

    mismatches: List[str] = []
    if len(active) != len(csv_rows):
        mismatches.append(f"Row count mismatch: tasks.json has {len(active)}, tasks.csv has {len(csv_rows)}.")
        return mismatches

    for task, row in zip(active, csv_rows):
        tid = task.get("task_id", "")
        for field in ("task_id", "domain", "image_path", "image_context", "source_url", "license", "qa_status", "reviewer_notes"):
            if str(task.get(field, "")) != str(row.get(field, "")):
                mismatches.append(f"{tid} CSV field '{field}' out of sync with tasks.json.")
    return mismatches


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Project Aid tasks against PDF rules & QA criteria.")
    parser.add_argument("--tasks", default="metadata/tasks.json", help="Path to tasks.json (relative to --base-dir)")
    parser.add_argument("--export-phase1", help="Export clean Phase 1 payload to specified JSON file")
    parser.add_argument("--qa-results", default="metadata/qa_results.json", help="Path to save QA results JSON")
    parser.add_argument("--base-dir", default=".", help="Base directory of the project")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any task is rejected or has warnings")
    args = parser.parse_args()

    tasks_file = args.tasks if os.path.isabs(args.tasks) else os.path.join(args.base_dir, args.tasks)
    if not os.path.exists(tasks_file):
        print(f"Error: {tasks_file} does not exist.")
        return 1

    with open(tasks_file, "r", encoding="utf-8") as f:
        tasks = json.load(f)

    active_tasks = filter_active_tasks(tasks, base_dir=args.base_dir)
    results = validate_dataset(tasks, base_dir=args.base_dir)

    print("\n========================================================")
    print(f"   Project Aid QA Task Validator — {len(active_tasks)} Tasks Loaded")
    print("========================================================\n")

    status_counts = {"approved": 0, "needs_review": 0, "rejected": 0, "pending": 0}
    for task, res in zip(active_tasks, results):
        status_counts[res["computed_status"]] = status_counts.get(res["computed_status"], 0) + 1
        print(f"[{res['computed_status'].upper()}] Task: {res['task_id']} | Domain: {task.get('domain')}")
        print(f"  Note: \"{task.get('image_context')}\"")
        for err in res["blocking_errors"]:
            print(f"  ❌ BLOCKING: {err}")
        for warn in res["warning_flags"]:
            print(f"  ⚠️  WARNING: {warn}")
        print()

    csv_path = os.path.join(args.base_dir, "metadata/tasks.csv")
    csv_mismatches = check_csv_sync(tasks, csv_path, base_dir=args.base_dir)
    if csv_mismatches:
        print("⚠️  CSV Sync Issues:")
        for m in csv_mismatches:
            print(f"  - {m}")
        print()

    print("--------------------------------------------------------")
    print(
        f"Summary: {status_counts.get('approved', 0)} Approved | "
        f"{status_counts.get('needs_review', 0)} Needs Review | "
        f"{status_counts.get('rejected', 0)} Rejected"
    )
    print("--------------------------------------------------------\n")

    qa_results_path = args.qa_results if os.path.isabs(args.qa_results) else os.path.join(args.base_dir, args.qa_results)
    with open(qa_results_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"QA audit results saved to: {qa_results_path}")

    if args.export_phase1:
        clean_payload = build_phase1_payload(tasks, results, base_dir=args.base_dir)
        export_path = (
            args.export_phase1 if os.path.isabs(args.export_phase1) else os.path.join(args.base_dir, args.export_phase1)
        )
        with open(export_path, "w", encoding="utf-8") as f:
            json.dump(clean_payload, f, indent=2)
        print(f"Exported {len(clean_payload)} approved tasks to Phase 1 payload: {export_path}")

    if status_counts.get("rejected", 0) > 0:
        return 1
    if args.strict and (status_counts.get("needs_review", 0) > 0 or csv_mismatches):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
