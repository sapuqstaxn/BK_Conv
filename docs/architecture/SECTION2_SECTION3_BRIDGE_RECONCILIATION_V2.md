---
assistant_shelf:
  shelf_kind: cross_section_bridge_map
  file_kind: markdown
  status: active_reconciliation
  lifecycle: persistent_until_final_integration
  update_frequency: when_section_2_or_3_contract_changes
  stage: section_2_checkpoint
  default_selected: true
  physical_path: docs/architecture/SECTION2_SECTION3_BRIDGE_RECONCILIATION_V2.md
  logical_path: app_context/docs/architecture/SECTION2_SECTION3_BRIDGE_RECONCILIATION_V2.md
  design_handle: BP-S2-S3-BRIDGE-002
---

# Section 2 ↔ Section 3 Bridge Reconciliation V2

Status: `active_reconciliation_record`  
Date: `2026-07-13`  
Authority: `Section 2-side integration record`  
Section 3 code action required now: `none`

## 1. Why this reconciliation exists

The archived V1 scope contract states:

```text
Section 2 owns:
  upload_manifest.csv
  upload queue PDFs
  upload_index
  chunk_id / upload_name
  page_start / page_end
  quality
  expected upload scope

Section 3 owns:
  return discovery
  return coverage
  normalization and evidence adoption
```

That contract accurately recorded one older implementation arrangement, but it
no longer matches the current modularization direction.

The completed Section 2 slice owns only pre-conversion source inspection.
Current Section 3 architecture defines conversion models, lanes, lifecycle,
nomenclature, report schemas, canonical conversion stems, and legacy-name
parsing within `section3_conversion_exchange`.

Therefore the ownership bridge has changed conceptually:

```text
old:
  Section 2 creates physical upload scope
  → Section 3 evaluates returns against it

current direction:
  Section 2 may provide optional source-structure observations
  → Section 3 creates and owns conversion scope and conversion identity
  → Section 3 evaluates returns and evidence against its own conversion plan
```

## 2. Disposition of the old contract

```yaml
legacy_contract:
  archived_path: "docs/history/SECTION2_SECTION3_SCOPE_CONTRACT_V1_LEGACY.md"
  sha256: "31d5dd3435d0d1ece74b245f2943de32d6f16bd58235ce3464145321fe9eafc5"
  status: "superseded_for_current_modularization"
  preserve_for:
    - "genealogy"
    - "legacy behavior interpretation"
    - "migration planning"
  do_not_use_as:
    - "active ownership contract"
    - "instruction to the current Section 3 developer"
    - "proof that CSV is conversion identity authority"
```

The old record is not wrong as history. It is wrong as the current ownership
map.

## 3. Current ownership map

| Surface | Current Section 2 position | Current Section 3 position | Bridge status |
|---|---|---|---|
| Original PDF/source reference | Read-only input from Section 1 | Read-only conversion input | Shared upstream fact |
| Embedded outline | Observation only | May ignore or consult indirectly | Optional clue, not contract |
| Detected headings | Observation only | May ignore or consult indirectly | Optional clue, not contract |
| TOC candidate pages | Observation only | No required consumer | Human/review clue |
| Selected front-matter ranges | Observation only | No partition instruction | Future OCR preparation seam |
| `chapter_plan.csv` | Legacy compatibility surface; authority unresolved | May be borrowed as legacy guidance/manual fallback | Preserve, do not redesign now |
| Conversion plan | Not owned | Owned | No Section 2 dock required |
| Physical upload partitions | Not owned | Owned | Section 3-local |
| `upload_manifest.csv` | Not produced by detached Section 2 | Legacy/report compatibility or regenerable cache under Section 3 direction | Final integration must reconcile old writer |
| `upload_index` | Not owned | Conversion-local identity/order | Section 3-local |
| `chunk_id` / canonical stem | Not owned | Owned by Section 3 nomenclature | Section 3-local |
| Page ranges for conversion chunks | Not authoritative | Owned as physical conversion coordinates | Section 3-local |
| Return discovery and coverage | Not owned | Owned | Section 3-local |
| Normalized evidence package | Not owned | Owned | Section 3-local |
| Page-to-Markdown mapping | Not owned | Produced downstream from conversion evidence | No current S3→S2 bridge |
| Virtual structure | Deferred late-game | Not required for current conversion exchange | Future retrospective bridge |
| Assembly/marking guidance | Not owned | Not owned | Section 5/later |

## 4. Active bridge protocol

### 4.1 Required Section 2 → Section 3 bridge

```text
none
```

The active Section 2 capsule can be integrated without making Section 3 consume
its outputs.

### 4.2 Optional Section 2 → Section 3 clues

```text
source inspection report
outline observations
TOC-page candidates
selected source ranges
PDF capability assessment
recovery-route warnings
```

Rules:

```text
optional only
read-only
not conversion identity
not physical partition instructions
not expected-chunk authority
not naming inputs
```

Section 3 may later expose a human-reviewed action that consults these clues,
but no such consumer is required now.

### 4.3 Legacy compatibility bridge

```text
chapter_plan.csv
```

Current disposition:

```text
preserve old behavior
do not redesign during modularization
allow Section 3 to borrow it as guidance/manual fallback where legacy code does
not treat it as canonical conversion identity
revisit its writer, approval, and schema only during final integration
```

### 4.4 Section 3 → Section 2 bridge

Current forward-pipeline bridge:

```text
none
```

Possible future retrospective bridge:

```text
normalized conversion evidence
+ source/page correspondence
→ late-game virtual-structure refinement
```

This route is deferred. It must not be added to the current source-inspection
port.

## 5. Nomenclature compatibility

Current Section 3 direction states:

```text
identity carried by naming contracts and expected storage role
CSV used as compact report or regenerable cache
canonical project-scoped conversion stems
legacy names remain accepted aliases
```

Section 2 therefore must not:

```text
construct canonical chunk filenames
parse or redefine Section 3 revisions/lanes
turn proposal_unit_id into chunk_id
derive conversion identity from chapter_plan row order
```

No change is requested from the active Section 3 developer. This record only
protects Section 2 from publishing conflicting identities.

## 6. Change classification

```yaml
conceptual_ownership_change_from_legacy_contract: true
live_section2_dock_signature_changed: false
live_section3_dock_signature_changed: false
shared_runtime_schema_changed: false
section3_consumer_migration_required_now: false
dock_signout_required_now: false
final_integration_reconciliation_required: true
```

This is an archivist/integrator correction, not an implementation patch.

## 7. Final-integration reconciliation tasks

When all detached slices are assembled:

```text
locate the live writer of upload_manifest.csv
locate the live creator of 02_upload_queue PDFs
move or delegate those behaviors to the Section 3 conversion-plan boundary
preserve legacy CLI and artifact behavior through adapters
verify chapter_plan.csv is guidance rather than conversion identity authority
verify Section 3 naming contracts remain the canonical identity parser
verify return coverage is evaluated against the Section 3 conversion plan
add migration tests for old project folders and old upload names
```

Do not perform these movements against the active Section 3 branch without its
latest contract and tests.

## 8. Message to another Section 3 assistant

```text
Section 2 has been narrowed to detached, read-only source inspection and PDF
capability assessment. It no longer claims upload_manifest.csv, upload queue
PDFs, upload_index, chunk_id, or canonical conversion ranges.

No Section 3 code change is requested. During final integration, please treat
Section 2 outputs as optional source clues only. Preserve Section 3's own
conversion identity and nomenclature contracts, including legacy aliases.
chapter_plan.csv remains a legacy guidance surface whose final ownership has
not yet been redesigned.
```

## 9. Anti-drift tests

```text
Does Section 2 output any chunk identity or physical conversion plan?
Does Section 3 remain able to plan conversion without Section 2 outputs?
Is chapter_plan.csv being treated as optional legacy guidance rather than the
future identity authority?
Are CSV reports being mistaken for canonical conversion identity?
Is any retrospective Section 3 evidence loop being introduced into the forward
Section 2 route?
```
