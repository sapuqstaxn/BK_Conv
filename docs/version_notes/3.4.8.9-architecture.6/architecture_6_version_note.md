---
assistant_shelf:
  shelf_kind: version_context
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: "3.4"
  version: "3.4.8.9-architecture.6"
  default_selected: true
  review_status: current
  physical_path: docs/version_notes/3.4.8.9-architecture.6/architecture_6_version_note.md
  logical_path: app_context/docs/version_notes/3.4.8.9-architecture.6/architecture_6_version_note.md
---

# 3.4.8.9-architecture.6 — Section 3 coverage/recovery state classifiers

## Stem

Architecture.6 enters the sensitive Section 3 state layer without moving command
behavior. The goal is to make the missing state diagram explicit before any
one-button API or report-builder extraction.

## Branch

Added pure state helpers:

```text
book_pipeline_core/sections/section3_conversion_exchange/coverage_state.py
book_pipeline_core/sections/section3_conversion_exchange/recovery_policy.py
```

Added tests:

```text
tests/test_section3_coverage_state.py
tests/test_section3_recovery_policy.py
```

Updated legacy handles:

```text
S3-LH-008 current_return_status as mixed state bucket
S3-LH-009 retry_reason_code as overloaded control signal
S3-LH-010 manual/client/web returns bypass API state diagram
```

No behavior movement happened.

## Return

Architecture.7 can start replacing internal report-builder decisions with these
pure classifiers, but should still avoid moving API submit/poll/fetch or
normalization behavior.
