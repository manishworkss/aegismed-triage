# Architecture — AegisMed Triage

**AegisMed Triage** (`aegismed-triage`) enforces a multi-stage verification pipeline between raw clinical image acquisition and downstream Phase 1 benchmark payload release.

## 1. End-to-End Verification Flow

```mermaid
flowchart LR
    Raw["raw_downloads/<br/>Source Archive"] --> Dataset["datasets/&lt;domain&gt;/<br/>PT-XXXX.&lt;ext&gt;"]
    Dataset --> Validate["aegismed_triage.validation<br/>Rules, EXIF GPS, Cutout &amp; Blur Checks"]
    Dataset --> Dedup["aegismed_triage.deduplication<br/>SHA-256 + Rotated/Flipped dHash"]
    Registry["metadata/tasks.json<br/>+ schemas/*.schema.json"] --> Validate
    Validate --> Inspect["aegismed_triage.inspection<br/>Validation-Gated Human QA"]
    Dedup --> Inspect
    Inspect --> Sync["Synced Exports<br/>tasks.csv, qa_results.json,<br/>phase1_submission.json"]
    Sync --> Manifest["aegismed_triage.manifest<br/>metadata/manifest.sha256"]
```

## 2. Package Modules (`src/aegismed_triage/`)

| Module | Responsibility |
| :--- | :--- |
| `schema.py` | Runtime Draft 2020-12 JSON Schema enforcement against `schemas/task.schema.json` and `schemas/phase1_submission.schema.json`. |
| `validation.py` | Domain verification, context-note linting, format/frame/cutout/blur/oversharpening heuristics, EXIF GPS PII blocking, cross-task uniqueness, and CSV parity. |
| `inspection.py` | Human QA CLI (`--summary`, `--task`, `--approve`, `--reject`) that blocks approval whenever automated errors or warnings exist and updates all synced metadata artifacts. |
| `deduplication.py` | Exact SHA-256 hashing plus perceptual 64-bit `dHash` across original, horizontally flipped, and `90°`/`180°`/`270°` rotated orientations. |
| `manifest.py` | Deterministic SHA-256 manifest generation and verification (`metadata/manifest.sha256`). |
| `cli.py` | Unified `aegismed-triage` command dispatcher (`validate`, `inspect`, `dedup`, `manifest`, `schema-check`). |

## 3. Data Contracts

1. **Internal Registry (`metadata/tasks.json`, `metadata/tasks.csv`)**: Full provenance (`task_id`, `source_url`, `license`), review state (`qa_status`, `qa_flags`, `reviewer_notes`), and Phase 1 payload fields.
2. **External Phase 1 Submission (`metadata/phase1_submission.json`)**: Contains only `domain`, `image_path`, and `image_context` for approved tasks that pass all schema and safety gates. Downstream model evaluation never exposes `image_context` to the model under test.
3. **Reference Clinical Specification**: Stored at [Phase1_Expert_Instructions.pdf](Phase1_Expert_Instructions.pdf) (the original Phase 1 clinical benchmark specification).
