<p align="center">
  <img src="assets/logo.jpg" width="280" alt="AegisMed Triage Logo" />
</p>

# AegisMed Triage

**Safety-First Clinical Multimodal Triage Curation, Quality Assurance, and Verification Pipeline**

[![CI](https://github.com/manishworkss/aegismed-triage/actions/workflows/ci.yml/badge.svg)](https://github.com/manishworkss/aegismed-triage/actions/workflows/ci.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**AegisMed Triage** (`aegismed-triage`) is an enterprise-grade curation, schema enforcement, privacy screening, and clinical QA platform for **Phase 1** multimodal healthcare triage benchmarks, aligned with [docs/Phase1_Expert_Instructions.pdf](docs/Phase1_Expert_Instructions.pdf).

---

## 1. Phase 1 Clinical Triage Contract

Every curated task pairs a verified real-world photograph with a canonical domain and terse subject label:

1. **Clinical Image**: Single, unaltered, real-world photograph (`JPEG`/`PNG`/`WEBP`) — no AI-generated graphics, illustrations, Photoshop cutouts, multi-panel grids, watermarks, answer-revealing captions, visual PII, or EXIF GPS coordinates.
2. **Canonical Domain** (strictly one of five):
   - `Wound Triage`
   - `Skin Lesion Screening`
   - `Burn Classification`
   - `Rash Identification`
   - `Red-Eye Triage`
3. **Image Context Note**: One short sentence (`<= 16` words) plainly naming what the image shows (e.g., *"This is melanoma."*). Never include triage disposition, urgency, clinical reasoning, or treatment advice.

*(Prompt authoring, numbered target answers, expert reasoning, and pass/fail safety rubrics are built downstream from approved Phase 1 payloads.)*

---

## 2. Repository & Architecture Layout

```text
aegismed-triage/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   │   ├── clinical_task_submission.md
│   │   └── qa_defect_report.md
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/
│       └── ci.yml                       # Automated lint, schema, QA, dedup, manifest & tests
├── assets/
│   └── logo.jpg                         # AegisMed Triage emblem
├── datasets/                            # Curated clinical photos (PT-XXXX.<ext>)
│   ├── burn_classification/
│   ├── rash_identification/
│   ├── red_eye_triage/
│   ├── skin_lesion_screening/
│   └── wound_triage/
├── raw_downloads/                       # Unmodified source images (raw_PT-XXXX_<slug>.<ext>)
├── docs/
│   ├── ARCHITECTURE.md                  # Pipeline architecture & module boundaries
│   ├── ATTRIBUTION.md                   # Complete source URL & CC/PD license ledger
│   ├── CONTRIBUTING.md                  # Submission & verification workflow
│   ├── DATA_GOVERNANCE.md               # PII, EXIF, clinical quality & audit policy
│   └── Phase1_Expert_Instructions.pdf   # Reference Phase 1 clinical specification
├── metadata/
│   ├── tasks.json                       # Master registry (Phase 1 + QA provenance)
│   ├── tasks.csv                        # Tabular registry synchronized with tasks.json
│   ├── qa_results.json                  # Automated QA audit output
│   ├── phase1_submission.json           # Clean 3-field Phase 1 submission payload
│   └── manifest.sha256                  # Tamper-evident SHA-256 integrity manifest
├── schemas/
│   ├── task.schema.json                 # Draft 2020-12 schema for tasks.json
│   └── phase1_submission.schema.json    # Draft 2020-12 schema for phase1_submission.json
├── src/
│   └── aegismed_triage/                 # Core installable Python package
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py                       # Unified `aegismed-triage` CLI entrypoint
│       ├── schema.py                    # Runtime JSON Schema validator
│       ├── validation.py                # QA rule engine, cutout/blur/GPS checks & CSV sync
│       ├── inspection.py                # Validation-gated human QA approval workflow
│       ├── deduplication.py             # SHA-256 + rotation/flip-aware dHash scanner
│       └── manifest.py                  # SHA-256 manifest builder & verifier
├── tools/                               # Backwards-compatible CLI & sync wrappers
│   ├── validate_task.py
│   ├── inspect_image.py
│   ├── deduplicate.py
│   ├── auto_sync.sh
│   └── sync_daemon.py
├── tests/
│   ├── __init__.py
│   └── test_validation.py               # Unit, schema, manifest & live dataset suite
├── CHANGELOG.md
├── LICENSE
├── Makefile
├── pyproject.toml
├── README.md
└── SECURITY.md
```

---

## 3. Quickstart & CLI Reference

### Install Package
```bash
make install
# or directly via pip:
python3 -m pip install --no-build-isolation -e .
```

### Unified Enterprise CLI (`aegismed-triage` or `python3 -m aegismed_triage`)
```bash
# Run full enterprise verification gate (schema + strict QA + dedup + manifest + tests)
make verify

# Individual subcommands:
aegismed-triage schema-check
aegismed-triage validate --strict
aegismed-triage validate --export-phase1 metadata/phase1_submission.json --strict
aegismed-triage dedup --dir datasets --threshold 6 --strict
aegismed-triage manifest --verify

# Human QA review CLI (blocks approval if automated errors/warnings remain):
aegismed-triage inspect --summary
aegismed-triage inspect --task PT-0001
aegismed-triage inspect --task PT-0001 --approve --notes "Verified clear clinical finding. No PII."
aegismed-triage inspect --task PT-0001 --reject --notes "Watermark present in corner."
```

*(Legacy `python3 tools/validate_task.py`, `python3 tools/inspect_image.py`, and `python3 tools/deduplicate.py` entrypoints remain supported as thin wrappers over `aegismed_triage`.)*

---

## 4. Governance, Attribution & Security

- **Architecture & Contracts**: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **Data Governance & Zero-PII Policy**: [docs/DATA_GOVERNANCE.md](docs/DATA_GOVERNANCE.md)
- **Media Attribution & Licenses**: [docs/ATTRIBUTION.md](docs/ATTRIBUTION.md)
- **Contributing Guide**: [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md)
- **Security & Clinical Safety Reporting**: [SECURITY.md](SECURITY.md)
- **License**: Code and schemas are licensed under [MIT](LICENSE); clinical media retain their respective Public Domain / Creative Commons licenses documented in [docs/ATTRIBUTION.md](docs/ATTRIBUTION.md).
