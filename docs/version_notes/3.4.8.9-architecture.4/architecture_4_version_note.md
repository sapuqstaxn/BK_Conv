---
assistant_shelf:
  shelf_kind: version_context
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: "3.4"
  version: "3.4.8.9-architecture.4"
  default_selected: true
  review_status: current
  physical_path: docs/version_notes/3.4.8.9-architecture.4/architecture_4_version_note.md
  logical_path: app_context/docs/version_notes/3.4.8.9-architecture.4/architecture_4_version_note.md
---

# 3.4.8.9-architecture.4 Version Note

## Stem

Architecture.4 continues the structure-first pause before feature work.

The pressure is that old file identity was too weak. The app relied on folder
depth and giant CSV mediation to remember what files were. This made Section 3
hard to reason about and made legacy/manual/API returns look similar even when
their acquisition lanes were different.

## Branch

This patch adds pure naming and identity helpers only:

```text
book_pipeline_core/shared/nomenclature.py
book_pipeline_core/sections/section3_conversion_exchange/legacy_dialects.py
book_pipeline_core/sections/section3_conversion_exchange/identity_matching.py
```

It keeps compatibility wrappers in `book_pipeline.py`.

No files are renamed. No runtime behavior is moved. No CSV is replaced as a
report. The design rule is only made explicit:

```text
CSV may summarize, audit, or cache.
CSV must not be the primary identity authority.
```

Canonical names and parsers should make wrong-project, wrong-lane, wrong-range,
and wrong-revision placement detectable without reading a giant path CSV.

## Return

This patch prepares architecture.5 to extract additional pure Section 3 helpers
or begin Section 3 report-row helpers. It still should not move API
submit/poll/fetch behavior.
