# Changelog

All notable changes to **AegisMed Triage** (`aegismed-triage`) are documented in this file.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-15

### Added
- Rebranded platform to **AegisMed Triage** (`aegismed-triage`) with updated enterprise logo (`assets/logo.jpg`).
- Structured `src/aegismed_triage/` Python package with `pyproject.toml`, unified CLI (`aegismed-triage`), and individual console scripts (`aegismed-validate`, `aegismed-inspect`, `aegismed-dedup`, `aegismed-manifest`).
- Formal JSON Schemas (`schemas/task.schema.json`, `schemas/phase1_submission.schema.json`) and built-in runtime schema checker (`aegismed_triage.schema`).
- Reproducible SHA-256 integrity manifest generator and verifier (`metadata/manifest.sha256`).
- Enterprise documentation suite: `docs/ARCHITECTURE.md`, `docs/ATTRIBUTION.md`, `docs/CONTRIBUTING.md`, `docs/DATA_GOVERNANCE.md`, `SECURITY.md`, `LICENSE`, `Makefile`, and GitHub Actions CI + issue/PR templates.

### Changed
- Relocated reference specification PDF to `docs/Phase1_Expert_Instructions.pdf`.
- Converted `tools/validate_task.py`, `tools/inspect_image.py`, and `tools/deduplicate.py` into backwards-compatible wrappers over `aegismed_triage`.
- Replaced defective and flagged dataset images (`PT-0003`, `PT-0006`, `PT-0010`, `PT-0015`, `PT-0016`, `PT-0020`) with verified, unedited, PII-free clinical images and corrected `PT-0001` reviewer notes.

### Fixed
- Blocking rejection for 0-byte/corrupt images, unsupported formats, cutout backgrounds, blur/compression, and embedded EXIF GPS coordinates.
- Multi-orientation (`90°/180°/270°` + horizontal flip) perceptual deduplication and validation-gated human QA approval with automatic CSV/JSON synchronization.
- Verification-gated `tools/auto_sync.sh` preventing unvalidated commits from reaching `main`.
