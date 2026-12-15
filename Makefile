PYTHON ?= python3
PYTHONPATH := src

.PHONY: help install test validate dedup schema-check manifest verify-manifest export verify

help:
	@echo "AegisMed Triage — Enterprise QA & Build Targets"
	@echo "  make install          Install package in editable mode"
	@echo "  make test             Run unit & repository integrity test suite"
	@echo "  make schema-check     Validate JSON files against schemas/"
	@echo "  make validate         Run strict task & image QA validation"
	@echo "  make dedup            Run SHA-256 & orientation-aware dHash deduplication"
	@echo "  make manifest         Regenerate metadata/manifest.sha256"
	@echo "  make verify-manifest  Verify files against metadata/manifest.sha256"
	@echo "  make export           Export clean Phase 1 payload (metadata/phase1_submission.json)"
	@echo "  make verify           Run full enterprise verification gate"

install:
	$(PYTHON) -m pip install --no-build-isolation -e .

test:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m unittest -v tests/test_validation.py

schema-check:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m aegismed_triage schema-check

validate:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m aegismed_triage validate --strict

dedup:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m aegismed_triage dedup --dir datasets --threshold 6 --strict

manifest:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m aegismed_triage manifest

verify-manifest:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m aegismed_triage manifest --verify

export:
	PYTHONPATH=$(PYTHONPATH) $(PYTHON) -m aegismed_triage validate --export-phase1 metadata/phase1_submission.json --strict

verify: schema-check validate dedup verify-manifest test
