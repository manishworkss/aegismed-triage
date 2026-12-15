#!/usr/bin/env python3
"""
Background auto-sync watcher for AegisMed Triage.
Checks for workspace changes every 2.5 minutes (150s) and runs auto_sync.sh.
"""

import os
import signal
import subprocess
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
AUTO_SYNC_SH = os.path.join(SCRIPT_DIR, "auto_sync.sh")
_RUNNING = True


def _handle_stop(signum, frame):
    global _RUNNING
    _RUNNING = False


signal.signal(signal.SIGINT, _handle_stop)
signal.signal(signal.SIGTERM, _handle_stop)


def main() -> int:
    print("AegisMed Triage auto-sync daemon started. Checking every 150 seconds...")
    while _RUNNING:
        time.sleep(150)
        if not _RUNNING:
            break
        try:
            res = subprocess.run([AUTO_SYNC_SH], capture_output=True, text=True)
            if res.returncode != 0:
                msg = (res.stderr or res.stdout).strip()
                print(f"[AutoSync Failed (exit {res.returncode})] {msg}", file=sys.stderr)
            elif "Changes detected" in res.stdout:
                print(f"[AutoSync] {res.stdout.strip()}")
        except Exception as exc:
            print(f"[AutoSync Error] {exc}", file=sys.stderr)
    print("AegisMed Triage auto-sync daemon stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
