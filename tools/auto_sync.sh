#!/usr/bin/env bash
# Auto-sync script for Project Aid: Healthcare Multimodal Triage
# Validates QA checks and unit tests before committing and pushing tracked project paths.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

if [ -n "$(git status --porcelain)" ]; then
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Changes detected. Running QA validation and tests before sync..."
    python3 tools/validate_task.py
    python3 tools/deduplicate.py --dir datasets --threshold 6
    python3 -m unittest tests/test_validation.py

    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Verification passed. Syncing to GitHub..."
    git add -u
    git add -- assets datasets metadata raw_downloads tests tools README.md .gitignore Project_Aid_Expert_Instructions.pdf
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
