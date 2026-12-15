#!/usr/bin/env python3
"""
AegisMed Triage — Backwards-Compatible Inspection CLI Wrapper
Delegates all inspection and QA gate logic to `aegismed_triage.inspection`.
"""

import os
import sys

_SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from aegismed_triage.inspection import (  # noqa: E402,F401
    inspect_task,
    list_summary,
    load_tasks,
    main,
    save_tasks,
    update_task_qa,
)

if __name__ == "__main__":
    sys.exit(main())
