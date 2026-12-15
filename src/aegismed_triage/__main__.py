"""Module entrypoint for `python3 -m aegismed_triage`."""

import sys

from aegismed_triage.cli import main

if __name__ == "__main__":
    sys.exit(main())
