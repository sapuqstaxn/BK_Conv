---
assistant_shelf:
  shelf_kind: modularization_checkpoint
  file_kind: markdown
  status: active
  lifecycle: persistent_until_superseded
  stage: section_2_source_structure_inspection
  design_handle: BP-S2-INSPECT-CHK-000
reentry_node:
  cluster_id: BP-S2-SOURCE-INSPECTION-CHECKPOINT-V0
  parent_id: BP-S2-WORKFLOW-SUSPICION-V2-1
  status: active_checkpoint
  cell_size: standard
  false_friends:
    - source observations are Section 3 evidence
    - command_inspect is a pure inspection command
    - low_toc_page rows should disappear during observation
    - chapter plan projection belongs in the inspection dock
    - page-size merging is semantic structure inspection
---

# Section 2 Source-Structure Inspection — Re-entry Checkpoint V0

Date: `2026-07-12`  
Code state: `detached_read_only`  
Live manager/application change: `none`

## Stem

The old Section 2 region was suspected of owning evidence. Verification showed
that it does not create post-conversion evidence. It creates source-level
observations, then mixes them with legacy proposal and control behavior inside
the same command.

## Branch

Completed:

```text
31 legacy functions classified
13 legacy artifacts classified
pre-conversion observation mechanics extracted
manual source-range validation extracted
legacy observation shapes preserved as projections
post-conversion evidence ownership explicitly excluded
```

Active dock:

```text
Section2SourceStructureInspectionPort
PureSection2SourceInspectionDock
```

Outputs:

```text
OutlineObservation
TocPageCandidate
HeadingObservation
SelectedSourceRange
InspectionWarning
SourceInspectionReport
```

No live files are written.

Earlier artifacts:

```text
Section 2 characterization capsule v0:
  remains the legacy behavior test bank

Section 2 read-only virtual-structure capsule v1:
  remains provisional exploration
  virtual-structure and OCR-transport surfaces are inactive by default

this capsule:
  active narrowed extraction for pre-conversion source inspection
```

## Return

The next safe local work is limited to adapters and review rendering that
consume this read-only report without creating chapter plans.

Stop for discussion before:

```text
rewiring command_inspect
changing any legacy filename
changing chapter_plan.csv creation
dropping or deduplicating observations
opening an OCR-assistant transport
using Section 3 evidence retrospectively
```

Re-entry order:

```text
1. SECTION2_WORKFLOW_SUSPICION_ADDENDUM_V2_1
2. this checkpoint
3. verified classification map
4. extraction boundary
5. package CONTRACT.md
6. Section 2 legacy characterization capsule v0
7. Section 3 nomenclature and evidence contracts
```
