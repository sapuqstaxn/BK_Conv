---
assistant_shelf:
  shelf_kind: reentry_checkpoint
  file_kind: markdown
  status: active
  lifecycle: persistent_until_superseded
  update_frequency: checkpoint_or_protocol_change
  stage: section_2_source_inspection
  default_selected: true
  design_handle: BP-S2-PDF-CAP-REENTRY-001
reentry_node:
  cluster_id: BP-S2-PDF-CAPABILITY-V1
  parent_id: BP-S2-SOURCE-STRUCTURE-INSPECTION-V0
  status: active_checkpoint
  cell_size: standard
  exact_handles:
    - PyMuPdfSourceAdapter
    - PyMuPdfCapabilityAssessmentDock
    - Section2PdfCapabilityAssessmentPort
    - PdfCapabilityAssessment
    - RecoveryRoute
  semantic_beacons:
    - determine viable PDF recovery route
    - embedded outline absent or incomplete
    - text layer absent or illegible
    - manually locate printed contents
    - defer OCR assistant transport
  false_friends:
    - capability assessment detects the chapter plan
    - renderable means OCR-readable
    - searchable text means correct contents
    - embedded outline is authoritative
    - external OCR is implemented
  active_successor: null
  last_patch: section2-pdf-capability-v1
  revision_reason: replace premature detection expectations with source capability assessment
---

# Section 2 PDF Capability Assessment — Re-entry Checkpoint V1

Status: `active_checkpoint`  
Date: `2026-07-12`  
Live application mutation: `none`  
Shared protocol migration: `none`

## 1. Stem — obstruction clarified

The practical obstruction is not a missing chapter-detection function. The
source PDF itself may lack a usable embedded outline and may expose no reliable
text layer. Printed contents can remain visible to a person while being
unavailable to text heuristics.

The implemented movement is therefore:

```text
real PDF
→ bounded read-only capability snapshot
→ explicit channel assessment
→ recovery-route report
```

It stops before structure generation.

## 2. Completed transformation

Added:

```text
source_adapter.py
capability_assessment.py
capability_dock.py
report_rendering.py
```

New additive contracts:

```text
PdfSourceSnapshot
EmbeddedOutlineCapability
TextLayerCapability
RenderingCapability
RecoveryRoute
PdfCapabilityAssessment
Section2PdfCapabilityAssessmentPort
```

New default adapter/dock:

```text
PyMuPdfSourceAdapter
PyMuPdfCapabilityAssessmentDock
```

## 3. Route behavior

```text
usable embedded outline:
  recommend read-only outline review

TOC-like extracted text:
  recommend candidate-page review

no useful machine clues but rendering works:
  recommend manual printed-contents location

printed range may need OCR:
  describe a deferred external OCR handoff
  do not submit, wait, or download

inaccessible PDF:
  recommend unlocking or replacing the source

local rendering failure:
  recommend trusted external viewer inspection
```

## 4. Compatibility

```text
existing Section2SourceStructureInspectionPort signature changed: no
existing PureSection2SourceInspectionDock behavior changed: no
legacy artifact schemas changed: no
chapter_plan.csv changed: no
Section 1 protocol changed: no
Section 3 protocol changed: no
Section 5 protocol changed: no
dock sign-out required: no
```

The capability port is additive and optional.

## 5. Important non-claims

This capsule does not:

```text
detect or approve chapters
write a review report
write legacy inspection files
render preview images to disk
extract a selected PDF range
perform OCR
communicate with another assistant
produce conversion evidence
```

## 6. Re-entry route

Open:

```text
1. this checkpoint
2. SECTION2_PDF_CAPABILITY_ASSESSMENT_MODEL_V1
3. SECTION2_SOURCE_STRUCTURE_INSPECTION_REENTRY_CHECKPOINT_V0
4. SECTION2_WORKFLOW_SUSPICION_ADDENDUM_V2_1
5. package CONTRACT.md
```

Run:

```text
python -m pytest -q
python tools/validate_capsule.py
```

## 7. Next discussion gate

Stop before:

```text
binding the capability dock into command_inspect or the manager
writing/opening reports in the application
persisting capability status
automatically rendering selected ranges to files
creating an OCR CLI transport
promoting any route output into chapter_plan.csv
```

Anti-drift test:

> Is the next patch making the obstruction visible and routable, or is it
> pretending the obstruction has been solved?
