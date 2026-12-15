#!/usr/bin/env python3
"""
AegisMed Triage — Backwards-Compatible Validation CLI Wrapper
Delegates all validation logic to `aegismed_triage.validation`.
"""

import os
import sys

_SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from aegismed_triage.validation import (  # noqa: E402,F401
    ALLOWED_IMAGE_FORMATS,
    CSV_FIELDNAMES,
    DISPOSITION_PATTERNS,
    VAGUE_PATTERNS,
    VALID_DOMAINS,
    build_phase1_payload,
    check_csv_sync,
    filter_active_tasks,
    main,
    sync_tasks_csv,
    validate_context_note,
    validate_dataset,
    validate_domain,
    validate_image_file,
    validate_task_entry,
)

if __name__ == "__main__":
    sys.exit(main())
