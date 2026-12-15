"""
AegisMed Triage — Unified Enterprise CLI
Routes subcommands: validate, inspect, dedup, manifest, schema-check.
"""

import argparse
import sys
from typing import List, Optional

from aegismed_triage import __project_name__, __version__
from aegismed_triage.deduplication import main as dedup_main
from aegismed_triage.inspection import main as inspect_main
from aegismed_triage.manifest import main as manifest_main
from aegismed_triage.schema import validate_repository_schemas
from aegismed_triage.validation import main as validate_main


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="aegismed-triage",
        description=f"{__project_name__} v{__version__} — Clinical Multimodal Triage QA CLI",
    )
    parser.add_argument("--version", action="version", version=f"{__project_name__} {__version__}")
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    subparsers.add_parser("validate", help="Run task validation and Phase 1 export", add_help=False)
    subparsers.add_parser("inspect", help="Inspect a task or approve/reject QA status", add_help=False)
    subparsers.add_parser("dedup", help="Run SHA-256 and perceptual dHash deduplication", add_help=False)
    subparsers.add_parser("manifest", help="Generate or verify SHA-256 repository manifest", add_help=False)
    schema_parser = subparsers.add_parser(
        "schema-check", help="Validate metadata JSON files against schemas/"
    )
    schema_parser.add_argument("--base-dir", default=".", help="Project base directory")

    args, remainder = parser.parse_known_args(argv)
    if not args.command:
        parser.print_help()
        return 1

    if args.command == "validate":
        return validate_main(remainder)
    if args.command == "inspect":
        return inspect_main(remainder)
    if args.command == "dedup":
        return dedup_main(remainder)
    if args.command == "manifest":
        return manifest_main(remainder)
    if args.command == "schema-check":
        errors = validate_repository_schemas(base_dir=args.base_dir)
        if errors:
            print("❌ Schema validation failed:")
            for err in errors:
                print(f"  - {err}")
            return 1
        print("✅ All metadata files conform to JSON Schemas.")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
