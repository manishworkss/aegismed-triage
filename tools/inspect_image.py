#!/usr/bin/env python3
"""
Project Aid — Image & Task Inspection Tool
Allows human reviewers to inspect image properties, verify clinical notes,
and manage the validation-gated human QA approval workflow.
"""

import argparse
import hashlib
import json
import os
import sys
from typing import Any, Dict, List
from PIL import Image

try:
    from tools.validate_task import (
        build_phase1_payload,
        sync_tasks_csv,
        validate_dataset,
        validate_task_entry,
    )
except ImportError:
    from validate_task import (
        build_phase1_payload,
        sync_tasks_csv,
        validate_dataset,
        validate_task_entry,
    )


def load_tasks(tasks_path: str = "metadata/tasks.json") -> List[Dict[str, Any]]:
    """Loads task entries from tasks.json."""
    if not os.path.exists(tasks_path):
        return []
    with open(tasks_path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_tasks(tasks: List[Dict[str, Any]], tasks_path: str = "metadata/tasks.json") -> None:
    """Persists task entries to tasks.json."""
    with open(tasks_path, "w", encoding="utf-8") as f:
        json.dump(tasks, f, indent=2)


def _resolve_base_dir(tasks_path: str, base_dir: str = ".") -> str:
    if base_dir != ".":
        return base_dir
    abs_tasks = os.path.abspath(tasks_path)
    parent = os.path.dirname(abs_tasks)
    if os.path.basename(parent) == "metadata":
        return os.path.dirname(parent)
    return base_dir


def _sha256_prefix(filepath: str, length: int = 12) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()[:length]


def inspect_task(task_id: str, tasks_path: str = "metadata/tasks.json", base_dir: str = ".") -> int:
    """Displays task metadata, image technical metrics, and live validation checks."""
    resolved_base = _resolve_base_dir(tasks_path, base_dir)
    tasks = load_tasks(tasks_path)
    target = next((t for t in tasks if t.get("task_id") == task_id), None)

    if not target:
        print(f"Task '{task_id}' not found in {tasks_path}")
        return 1

    res = validate_task_entry(target, base_dir=resolved_base)
    img_rel = target.get("image_path", "")
    img_path = img_rel if os.path.isabs(img_rel) else os.path.join(resolved_base, img_rel)

    print("\n========================================================")
    print(f"       Task Inspection: {task_id}")
    print("========================================================")
    print(f"Domain:          {target.get('domain')}")
    print(f"Context Note:    \"{target.get('image_context')}\"")
    print(f"Image Path:      {img_rel}")
    print(f"Source URL:      {target.get('source_url', 'N/A')}")
    print(f"License:         {target.get('license', 'N/A')}")
    print(f"QA Status:       {target.get('qa_status', 'pending').upper()}")
    print(f"Computed Status: {res['computed_status'].upper()}")
    print(f"Reviewer Notes:  {target.get('reviewer_notes', 'None')}")

    if os.path.exists(img_path):
        try:
            with Image.open(img_path) as img:
                w, h = img.size
                print("\nImage Technical Details:")
                print(f"  Dimensions:    {w} x {h} px")
                print(f"  Format:        {img.format}")
                print(f"  Color Mode:    {img.mode}")
                print(f"  Aspect Ratio:  {(w / h):.2f}:1")
                print(f"  File Size:     {os.path.getsize(img_path) / 1024:.1f} KB")
                print(f"  SHA-256:       {_sha256_prefix(img_path)}...")
                info = res.get("image_info", {})
                if "sharpness_var" in info:
                    print(f"  Sharpness Var: {info['sharpness_var']}")
                if "border_flat_pct" in info:
                    print(f"  Border Flat %: {info['border_flat_pct']}%")
                print(f"  EXIF GPS PII:  {'YES' if info.get('has_gps_coords') else 'No'}")
                if info.get("software"):
                    print(f"  EXIF Software: {info['software']}")
        except Exception as e:
            print(f"\nImage Error: {e}")
    else:
        print(f"\n⚠️ Image file missing: {img_path}")

    if res["blocking_errors"]:
        print("\nBlocking Errors:")
        for err in res["blocking_errors"]:
            print(f"  ❌ {err}")
    if res["warning_flags"]:
        print("\nWarning Flags:")
        for warn in res["warning_flags"]:
            print(f"  ⚠️  {warn}")

    print("========================================================\n")
    return 0


def update_task_qa(
    task_id: str,
    new_status: str,
    notes: str,
    tasks_path: str = "metadata/tasks.json",
    base_dir: str = ".",
) -> int:
    """Updates task QA status after enforcing validation rules and syncing metadata artifacts."""
    resolved_base = _resolve_base_dir(tasks_path, base_dir)
    tasks = load_tasks(tasks_path)
    target = next((t for t in tasks if t.get("task_id") == task_id), None)

    if not target:
        print(f"Task '{task_id}' not found.")
        return 1

    # Validate candidate update before persisting approval
    candidate = dict(target)
    candidate["qa_status"] = new_status
    candidate["reviewer_notes"] = notes
    res = validate_task_entry(candidate, base_dir=resolved_base)
    all_flags = res["blocking_errors"] + res["warning_flags"]

    if new_status == "approved" and all_flags:
        print(f"❌ Cannot approve Task '{task_id}' due to unresolved validation issues:")
        for flag in all_flags:
            print(f"  - {flag}")
        return 1

    target["qa_status"] = new_status
    target["qa_flags"] = all_flags
    target["reviewer_notes"] = notes
    save_tasks(tasks, tasks_path)

    metadata_dir = os.path.dirname(os.path.abspath(tasks_path))
    csv_path = os.path.join(metadata_dir, "tasks.csv")
    sync_tasks_csv(tasks, csv_path)

    qa_results_path = os.path.join(metadata_dir, "qa_results.json")
    results = validate_dataset(tasks, base_dir=resolved_base)
    with open(qa_results_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    phase1_path = os.path.join(metadata_dir, "phase1_submission.json")
    if os.path.exists(phase1_path):
        payload = build_phase1_payload(tasks, results, base_dir=resolved_base)
        with open(phase1_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

    print(f"✅ Successfully updated Task '{task_id}': status='{new_status}', flags={len(all_flags)}")
    return 0


def list_summary(tasks_path: str = "metadata/tasks.json") -> int:
    """Prints QA status counts across all tasks."""
    tasks = load_tasks(tasks_path)
    active = [t for t in tasks if not t.get("_schema_note")]
    print(f"\nTotal Tasks: {len(active)}")
    counts: Dict[str, int] = {}
    for t in active:
        status = t.get("qa_status", "pending")
        counts[status] = counts.get(status, 0) + 1

    print("Status Breakdown:")
    for status, count in counts.items():
        print(f"  {status.upper():15}: {count}")
    print()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect task and manage human QA approval status.")
    parser.add_argument("--task", help="Task ID to inspect")
    action_group = parser.add_mutually_exclusive_group()
    action_group.add_argument("--approve", action="store_true", help="Approve task after human inspection")
    action_group.add_argument("--reject", action="store_true", help="Reject task")
    parser.add_argument("--notes", help="Reviewer notes (required when approving/rejecting)")
    parser.add_argument("--summary", action="store_true", help="Display summary status of all tasks")
    parser.add_argument("--tasks-file", default="metadata/tasks.json", help="Path to tasks.json")
    parser.add_argument("--base-dir", default=".", help="Project base directory")
    args = parser.parse_args()

    if args.summary:
        return list_summary(args.tasks_file)

    if not args.task:
        parser.print_help()
        return 1

    if args.approve or args.reject:
        if not args.notes or not args.notes.strip():
            print("Error: --notes must be provided when approving or rejecting a task.")
            return 1
        new_status = "approved" if args.approve else "rejected"
        return update_task_qa(args.task, new_status, args.notes.strip(), args.tasks_file, base_dir=args.base_dir)

    return inspect_task(args.task, args.tasks_file, base_dir=args.base_dir)


if __name__ == "__main__":
    sys.exit(main())
