# Section 2 Source-Structure Inspection Contract

Status: `detached_read_only_v0`  
Scope: pre-conversion source inspection only  
Reserved package: `book_pipeline_core.sections.section2_source_structure_inspection`

## Purpose

This slice inspects source-level structural clues before conversion:

```text
source page text and embedded outline
→ TOC-like page observations
→ heading-like observations
→ manually selected source ranges
→ warnings and legacy observation projections
```

The word `evidence` is intentionally avoided. Normalized conversion evidence,
source-to-Markdown correspondence, page coverage, and locator packages arise
after Section 3.

## Inputs

The pure dock accepts already supplied values:

```text
source_ref
physical page count
PyMuPDF-like outline items
zero or more extracted page texts
zero or more manually selected source ranges
```

PDF opening, page rendering, filesystem writes, and external assistant
communication belong behind later adapters.

## Outputs

```text
OutlineObservation
TocPageCandidate
HeadingObservation
SelectedSourceRange
InspectionWarning
SourceInspectionReport
```

All outputs are immutable read-only values.

## Compatibility projections

The slice can return rows compatible with these legacy observation artifacts:

```text
01_plan/pdf_outline.csv
01_plan/possible_toc_pages.csv
01_plan/chapter_candidates.csv
01_plan/pdf_info.txt
01_plan/toc_pages_text.md
```

It does not write those files.

## Owned mechanics

```text
legacy TOC score
legacy heading-like text heuristic
outline observation normalization
legacy observation-row projections
manual source-range validation
non-fatal inspection warnings
```

## Explicit non-ownership

```text
chapter_plan.csv
chapter_plan_suggested.csv
chapter identities
proposal approval
process_now
quality
physical upload partitions
chunk naming
conversion returns
normalized evidence packages
page-to-Markdown mappings
assembly order
virtual structure
OCR-assistant transport
```

## Observation-preservation rule

The inspection slice does not silently deduplicate, prioritize, or remove valid
observations.

In particular, `low_toc_page` heading observations remain visible. Filtering,
source priority, same-page collision resolution, and range projection belong to
legacy proposal logic or a future reviewed workflow.

## Reserved dock

```python
Section2SourceStructureInspectionPort
PureSection2SourceInspectionDock
```

The dock is additive and detached. It does not replace the earlier legacy
compatibility port.

## Mutation rule

Every public operation in this package is read-only. No operation may:

```text
open or mutate the live project
write CSV/Markdown/HTML/PNG files
create chapter_plan.csv
call Section 3
submit to an OCR assistant
promote observations into approved structure
```

## Workflow-suspicion rule

The following legacy functions remain outside the package:

```text
command_inspect
make_chapter_review_html
top_level_outline_to_chapter_plan
candidates_to_chapter_plan
build_chapter_plan_from_source
command_chapter_plan_source
command_chapter_plan_from_outline
merge_small_units
command_chapter_plan_smart
```

They mix observation, proposal, control, or physical-partition pressure and must
be revisited only after workflow ownership is verified.


## Additive PDF capability-assessment port

The capsule also exposes a separate read-only port for real PDF sources:

```python
Section2PdfCapabilityAssessmentPort
PyMuPdfCapabilityAssessmentDock
```

Movement:

```text
PDF source
→ bounded front-matter snapshot
→ outline/text/rendering capability assessment
→ recovery-route report
```

This port may open a PDF read-only through PyMuPDF. It does not write source,
preview, report, or project files.

### Capability outputs

```text
PdfSourceSnapshot
EmbeddedOutlineCapability
TextLayerCapability
RenderingCapability
RecoveryRoute
PdfCapabilityAssessment
```

The assessment distinguishes availability from correctness:

```text
embedded outline present != complete structure
extractable text searchable != correct contents
page renderable != OCR-readable
```

### External OCR boundary

`prepare_external_ocr_handoff` is a deferred route description only. The
capsule does not:

```text
open a saved assistant link
submit a prompt
wait for completion
download a CSV
approve imported structure
```

A future CLI or inter-assistant adapter may consume a manually selected source
range after that protocol is designed.

### Report rendering

The package can return in-memory Markdown or HTML strings:

```python
render_capability_report_markdown
render_capability_report_html
```

Writing, opening, or persisting those reports belongs to a later application
adapter.
