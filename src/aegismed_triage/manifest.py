"""
AegisMed Triage — SHA-256 Dataset & Metadata Integrity Manifest
Generates and verifies deterministic SHA-256 checksums across datasets, raw sources,
metadata registries, JSON schemas, and reference specifications.
"""

import argparse
import hashlib
import os
import sys
import tempfile
from typing import Dict, List, Optional, Tuple

TRACKED_DIRECTORIES = ("datasets", "raw_downloads", "schemas")
TRACKED_FILES = (
    "metadata/tasks.json",
    "metadata/tasks.csv",
    "metadata/phase1_submission.json",
    "docs/Phase1_Expert_Instructions.pdf",
)
DEFAULT_MANIFEST_PATH = "metadata/manifest.sha256"


def _sha256_file(filepath: str) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def collect_tracked_paths(base_dir: str = ".") -> List[str]:
    """Returns sorted relative POSIX paths of all tracked artifacts."""
    paths: List[str] = []
    for rel_dir in TRACKED_DIRECTORIES:
        full_dir = os.path.join(base_dir, rel_dir)
        if not os.path.exists(full_dir):
            continue
        for root, _, files in os.walk(full_dir):
            for fname in files:
                if fname.startswith("."):
                    continue
                abs_path = os.path.join(root, fname)
                rel_path = os.path.relpath(abs_path, base_dir).replace(os.sep, "/")
                paths.append(rel_path)

    for rel_file in TRACKED_FILES:
        abs_path = os.path.join(base_dir, rel_file)
        if os.path.exists(abs_path):
            paths.append(rel_file)

    return sorted(set(paths))


def build_manifest(base_dir: str = ".") -> Dict[str, str]:
    """Computes SHA-256 checksums for all tracked repository artifacts."""
    manifest: Dict[str, str] = {}
    for rel_path in collect_tracked_paths(base_dir=base_dir):
        manifest[rel_path] = _sha256_file(os.path.join(base_dir, rel_path))
    return manifest


def _resolve_manifest_path(base_dir: str, rel_or_abs: str) -> str:
    """Resolves a manifest path and blocks traversal outside base_dir."""
    base_abs = os.path.abspath(base_dir)
    if os.path.isabs(rel_or_abs):
        target_abs = os.path.abspath(rel_or_abs)
        if base_dir != "." and os.path.commonpath([base_abs, target_abs]) != base_abs:
            raise ValueError(f"Manifest path '{rel_or_abs}' escapes base directory '{base_dir}'.")
        return target_abs
    target_abs = os.path.abspath(os.path.join(base_abs, rel_or_abs))
    if os.path.commonpath([base_abs, target_abs]) != base_abs:
        raise ValueError(f"Manifest path '{rel_or_abs}' escapes base directory '{base_dir}'.")
    return target_abs


def write_manifest(base_dir: str = ".", output_rel: str = DEFAULT_MANIFEST_PATH) -> str:
    """Atomically writes SHA-256 manifest in standard sha256sum format."""
    manifest = build_manifest(base_dir=base_dir)
    out_path = _resolve_manifest_path(base_dir, output_rel)
    parent = os.path.dirname(os.path.abspath(out_path))
    os.makedirs(parent, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".tmp_", suffix=".sha256", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            for rel_path, digest in manifest.items():
                f.write(f"{digest}  {rel_path}\n")
        os.replace(tmp_path, out_path)
    except Exception:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise
    return out_path


def verify_manifest(base_dir: str = ".", manifest_rel: str = DEFAULT_MANIFEST_PATH) -> Tuple[bool, List[str]]:
    """Verifies current files against an existing SHA-256 manifest."""
    try:
        manifest_path = _resolve_manifest_path(base_dir, manifest_rel)
    except ValueError as exc:
        return False, [str(exc)]
    if not os.path.exists(manifest_path):
        return False, [f"Manifest file not found: {manifest_rel}"]

    expected: Dict[str, str] = {}
    errors: List[str] = []
    with open(manifest_path, "r", encoding="utf-8") as f:
        for line_no, raw_line in enumerate(f, start=1):
            line = raw_line.strip()
            if not line:
                continue
            parts = line.split("  ", 1)
            if len(parts) != 2:
                errors.append(f"Malformed manifest line {line_no}: {line!r}")
                continue
            expected[parts[1]] = parts[0]

    actual = build_manifest(base_dir=base_dir)
    for rel_path, digest in expected.items():
        if rel_path not in actual:
            errors.append(f"Missing tracked file: {rel_path}")
        elif actual[rel_path] != digest:
            errors.append(
                f"Checksum mismatch for {rel_path}: "
                f"expected {digest[:12]}..., got {actual[rel_path][:12]}..."
            )

    for rel_path in actual:
        if rel_path not in expected:
            errors.append(f"Untracked artifact missing from manifest: {rel_path}")

    return len(errors) == 0, errors


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate or verify AegisMed Triage SHA-256 integrity manifest."
    )
    parser.add_argument("--base-dir", default=".", help="Project base directory")
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST_PATH, help="Manifest path")
    parser.add_argument(
        "--verify", action="store_true", help="Verify repository files against existing manifest"
    )
    args = parser.parse_args(argv)

    if args.verify:
        ok, errors = verify_manifest(base_dir=args.base_dir, manifest_rel=args.manifest)
        if not ok:
            print("❌ Manifest verification failed:")
            for err in errors:
                print(f"  - {err}")
            return 1
        print(f"✅ Manifest verified cleanly: {args.manifest}")
        return 0

    out_path = write_manifest(base_dir=args.base_dir, output_rel=args.manifest)
    print(f"✅ Wrote SHA-256 manifest ({len(build_manifest(args.base_dir))} entries): {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
