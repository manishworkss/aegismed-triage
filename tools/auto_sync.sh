#!/usr/bin/env bash
# Sync script for AegisMed Triage
# Verifies schemas, QA rules, deduplication, integrity manifest, and tests before pushing.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

export PYTHONPATH="${REPO_DIR}/src:${PYTHONPATH:-}"

if [ -n "$(git status --porcelain)" ]; then
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Changes detected. Running AegisMed Triage verification suite..."
    python3 -m aegismed_triage schema-check
    python3 -m aegismed_triage validate --strict
    python3 -m aegismed_triage dedup --dir datasets --threshold 6 --strict
    python3 -m aegismed_triage manifest --verify
    python3 -m unittest tests/test_validation.py

    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Verification passed. Syncing to GitHub..."
    git add -u
    git add -- .github assets datasets docs metadata raw_downloads schemas src tests tools \
        README.md .gitignore LICENSE Makefile pyproject.toml CHANGELOG.md SECURITY.md
    if [ -n "$(git diff --cached --name-only)" ]; then
        git commit -m "chore(sync): auto-sync verified dataset and tooling $(date '+%Y-%m-%d %H:%M:%S')"
        git push origin main
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] Push complete."
    else
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] No tracked project changes to commit."
    fi
else
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Workspace clean. Nothing to commit."
fi
