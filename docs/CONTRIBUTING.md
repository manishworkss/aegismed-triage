# Contributing to AegisMed Triage

## 1. Local Development Setup

```bash
# Editable install (recommended)
make install

# Or with optional lint/type/test dev extras
python3 -m pip install -e ".[dev]"
```

## 2. Adding or Updating a Clinical Task
1. Save the original downloaded source file under `raw_downloads/raw_PT-XXXX_<slug>.<ext>`.
2. Place the clean clinical photograph under `datasets/<domain_slug>/PT-XXXX.<ext>`.
3. Register the task in `metadata/tasks.json` with `qa_status: "pending"`, accurate `source_url`, and verified `license`.
4. Run deduplication and automated inspection:
   ```bash
   aegismed-triage dedup --dir datasets --threshold 6 --strict
   aegismed-triage inspect --task PT-XXXX
   ```
5. After visual & clinical verification against [Phase1_Expert_Instructions.pdf](Phase1_Expert_Instructions.pdf) and [DATA_GOVERNANCE.md](DATA_GOVERNANCE.md), approve via the gated CLI:
   ```bash
   aegismed-triage inspect --task PT-XXXX --approve --notes "<clinical verification summary>"
   ```
6. Regenerate the SHA-256 manifest and update [ATTRIBUTION.md](ATTRIBUTION.md):
   ```bash
   make manifest
   make export
   ```

## 3. Pre-Commit Verification Gate
All pull requests must pass:
```bash
make verify
```
Use [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`).
