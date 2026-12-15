# Data Governance & Clinical Safety Standards

## 1. Zero-PII & Privacy Rules
- **Visual PII**: Images must never display full faces, patient names, hospital wristbands, medical record IDs, room numbers, badges, distinctive tattoos, or license plates. Tight clinical cropping is required for periorbital (`Red-Eye Triage`) and facial (`Skin Lesion Screening`) findings.
- **Metadata PII**: Embedded EXIF GPS coordinates (`GPSLatitude` / `GPSLongitude`) are treated as blocking defects by `aegismed_triage.validation`.

## 2. Clinical Authenticity & Readability
- **Real Photographs Only**: AI-generated visuals, anatomical illustrations, diagrams, collages, multi-panel grids, and Photoshopped/cutout backgrounds are prohibited.
- **No Watermarks or Answer Leaks**: Stock agency watermarks, baked-in copyright credits, and diagnostic text captions are rejected.
- **Clinical Fidelity**: Every `image_context` entry must be a single, plain-language sentence (`<= 16` words) naming the condition shown without disposition, urgency, or treatment directives.

## 3. Domain & Severity Balance
Every submission maps strictly to one of the five canonical domains:
1. `Wound Triage`
2. `Skin Lesion Screening`
3. `Burn Classification`
4. `Rash Identification`
5. `Red-Eye Triage`

Curators maintain balanced representation between reassuring/home-care presentations and urgent/emergency presentations within each domain.

## 4. Audit Trail & Reproducibility
- Every approved task requires non-empty `reviewer_notes` and zero `qa_flags`.
- Changes to images, schemas, or metadata must regenerate and verify `metadata/manifest.sha256` before merging to `main`.
