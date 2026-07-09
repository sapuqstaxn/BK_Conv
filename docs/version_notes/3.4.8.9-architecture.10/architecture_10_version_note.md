---
assistant_shelf:
  shelf_kind: version_context
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: "3.4"
  version: "3.4.8.9-architecture.10"
  default_selected: true
  review_status: current
  physical_path: docs/version_notes/3.4.8.9-architecture.10/architecture_10_version_note.md
  logical_path: app_context/docs/version_notes/3.4.8.9-architecture.10/architecture_10_version_note.md
---

# Version Note — 3.4.8.9-architecture.10

## Stem

Architecture.10 follows architecture.9's upload workflow contract. It addresses
not-fully-successful API states as a routing problem over fixed operations, not
as a new automatic recovery engine.

## Branch

Added pure modules:

```text
book_pipeline_core/sections/section3_conversion_exchange/api_recovery_workflow.py
book_pipeline_core/sections/section3_conversion_exchange/return_nomenclature_gate.py
```

Added tests:

```text
tests/test_section3_api_recovery_workflow.py
tests/test_section3_return_nomenclature_gate.py
```

Updated durable handles:

```text
docs/investigations/3.4/section3_api_workflow_handles.md
docs/investigations/3.4/section3_api_workflow_handles.json
docs/investigations/3.4/section3_legacy_assumption_handles.md
docs/investigations/3.4/section3_legacy_assumption_handles.json
```

Added nomenclature proposal deposit:

```text
docs/investigations/3.4/section3_return_nomenclature_proposal.md
docs/investigations/3.4/section3_return_nomenclature_proposal.json
```

New handles:

```text
S3-LH-032 downloaded API return naming is not yet canonicalized
S3-LH-033 normalized evidence folder naming may inherit legacy chunk names
S3-LH-034 retry/repartition returns need revision identity
S3-LH-035 return item image IDs may not be project/chunk scoped
S3-LH-036 canonical target derivation should be observable before rename
```

## Return

No behavior movement:

```text
No API submit/poll/fetch extraction.
No automatic retry/refetch/reupload.
No timeout policy enforcement.
No UI change.
No report schema replacement.
No file rename.
No evidence movement.
```

Next safe unit: architecture.11 can add a dry-run recovery workflow preview report
using the architecture.10 recommendation rows.
