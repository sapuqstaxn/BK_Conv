---
assistant_shelf:
  shelf_kind: architecture_doc
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: "3.4"
  version: "3.4.8.9-architecture.4"
  default_selected: true
  review_status: current
  physical_path: docs/architecture/architecture_4_nomenclature_identity_helpers_plan.md
  logical_path: app_context/docs/architecture/architecture_4_nomenclature_identity_helpers_plan.md
---

# Architecture.4 Nomenclature / Identity Helpers Plan

## Stem

Architecture.4 extracts pure naming and identity helpers so Section 3 can stop
depending on giant CSV/path mediation as its main identity memory.

## Branch

Added system-wide project-scoped nomenclature:

```text
book_pipeline_core/shared/nomenclature.py
```

Added Section 3 pure helpers:

```text
book_pipeline_core/sections/section3_conversion_exchange/legacy_dialects.py
book_pipeline_core/sections/section3_conversion_exchange/identity_matching.py
```

Compatibility wrappers remain in `book_pipeline.py`.

This patch does not rename files. It defines how to parse/format names so
future patches can classify files that are in the wrong project/folder/lane
without consulting a giant CSV.

## Return

Next architecture step may extract more Section 3 pure helpers or compact report
row builders. It should still avoid moving API submit/poll/fetch behavior.
