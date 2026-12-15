# Security, Privacy & Clinical Safety Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `1.x` (`main`) | Yes |

## Reporting Privacy, PII, or Safety Vulnerabilities

AegisMed Triage treats clinical image privacy and patient-safety accuracy as critical defects:

- **PII / Metadata Exposure**: Any image containing identifiable faces, hospital wristbands, medical records, ID badges, distinctive tattoos, or embedded EXIF GPS coordinates.
- **Clinical Misclassification**: Any image whose `image_context` or `domain` contradicts the visual finding or could mislead downstream clinical triage rubric creation.
- **Tooling / CI Vulnerabilities**: Any bypass of validation gates, schema enforcement, or manifest verification.

### How to Report
Do **not** open a public issue containing unredacted patient data or sensitive coordinates.
Instead, open a GitHub Security Advisory on `manishworkss/aegismed-triage` or contact the maintainers directly with:
1. Affected `task_id` or file path.
2. Specific violation (`PII`, `EXIF GPS`, `clinical mismatch`, `copyright/watermark`, or `pipeline bug`).
3. Minimal reproduction or verification details.

### Remediation SLA
- Confirmed PII or EXIF leaks are quarantined and purged from active dataset branches within **24 hours**.
- Automated validation rules and unit tests are updated before closing any safety or security advisory.
