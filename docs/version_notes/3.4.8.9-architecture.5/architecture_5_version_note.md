---
assistant_shelf:
  shelf_kind: version_context
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: "3.4"
  version: "3.4.8.9-architecture.5"
  default_selected: true
  review_status: current
  physical_path: docs/version_notes/3.4.8.9-architecture.5/architecture_5_version_note.md
  logical_path: app_context/docs/version_notes/3.4.8.9-architecture.5/architecture_5_version_note.md
---

# Architecture.5 Version Note — Section 3 Compact Report Helpers

## Stem

Architecture.5 continues the no-feature modularization line. It does not move
API, return coverage, normalization, manual upload, or adoption behavior.

The problem addressed here is that old Section 3 reports could become hidden
identity registries. That contradicts the Architecture.4 nomenclature principle:

```text
CSV may summarize, audit, or cache.
CSV must not be the primary identity authority.
```

## Branch

This patch adds pure helpers only:

```text
book_pipeline_core/sections/section3_conversion_exchange/report_policy.py
book_pipeline_core/sections/section3_conversion_exchange/report_rows.py
```

It also keeps compatibility wrappers in `book_pipeline.py`.

The helpers support:

- compact previews instead of path spam
- grouped status counts
- blocked absolute-path identity references
- compact identity/mismatch/legacy-handle rows

The patch also preserves the narrowed `.gitignore` token rules so docs/tests
containing the word token are not ignored.

## Return

Architecture.5 prepares for later Section 3 coverage/report extraction without
moving behavior. The next safe unit is Section 3 pure coverage-state
classification helpers, still before command extraction.
