---
assistant_shelf:
  shelf_kind: architecture_doc
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: "3.4"
  version: "3.4.8.9-architecture.5"
  default_selected: true
  review_status: current
  physical_path: docs/architecture/architecture_5_compact_report_helpers_plan.md
  logical_path: app_context/docs/architecture/architecture_5_compact_report_helpers_plan.md
---

# Architecture.5 Plan — Section 3 Compact Report Helpers

## Pressure

Section 3 gained stronger identity/nomenclature contracts in Architecture.4, but
old report logic still risks recreating the same problem in CSV form.

## Mediation

Extract tiny, pure, Section 3-local helpers that make the compact report policy
testable. Do not move behavior-heavy report builders yet.

## Concrete scope

Add:

```text
book_pipeline_core/sections/section3_conversion_exchange/report_policy.py
book_pipeline_core/sections/section3_conversion_exchange/report_rows.py
```

Keep wrappers in `book_pipeline.py`.

## Non-scope

No API submit/poll/fetch extraction.
No return coverage behavior movement.
No normalization movement.
No UI movement.
No file rename or migration.
No legacy/ad-hoc adoption behavior.

## Legacy handles

Architecture.5 adds `S3-LH-007`:

```text
report CSV as implicit identity registry
```

Reports may summarize identity; they do not own identity.
