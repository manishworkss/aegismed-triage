#!/usr/bin/env python3
"""
AegisMed Triage — Backwards-Compatible Deduplication CLI Wrapper
Delegates all deduplication logic to `aegismed_triage.deduplication`.
"""

import os
import sys

_SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from aegismed_triage.deduplication import (  # noqa: E402,F401
    check_duplicates,
    compute_dhash,
    compute_sha256,
    compute_variant_dhashes,
    hamming_distance,
    main,
    scan_images,
)

if __name__ == "__main__":
    sys.exit(main())
