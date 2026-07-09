---
assistant_shelf:
  shelf_kind: version_context
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: "3.4"
  version: "3.4.8.9-architecture.7"
  default_selected: true
  review_status: current
  physical_path: docs/version_notes/3.4.8.9-architecture.7/architecture_7_version_note.md
  logical_path: app_context/docs/version_notes/3.4.8.9-architecture.7/architecture_7_version_note.md
---

# 3.4.8.9-architecture.7 — Section 3 classifier integration adapters

## Stem

Architecture.7 enters the intense Section 3 report-decision layer. The old code
mixed API task state, artifact/download state, page coverage, normalization, and
recovery recommendations directly inside report builders.

The goal is not to trust or rewrite the old download logic. The goal is to route
report decisions through explicit classifier adapters while leaving behavior-heavy
commands in place.

## Branch

Added:

```text
book_pipeline_core/sections/section3_conversion_exchange/legacy_row_adapters.py
tests/test_section3_classifier_integration.py
```

The adapters translate old dict report rows into explicit axes:

```text
TaskState
ArtifactState
CoverageState
NormalizationState
RecoveryDecision
```

Existing report schemas and CLI behavior remain unchanged.

Added/updated legacy handles:

```text
S3-LH-011 inline report-builder classification logic
S3-LH-012 external CSV labels differ from internal enum names
S3-LH-013 refetch/retry predicates are behavior gates
S3-LH-014 active/pending API states lack timeout policy
S3-LH-015 missing return lacks reupload-then-download orchestration plan
```

## Return

Architecture.8 can continue by integrating classifiers into one more isolated
report-decision surface, or pause to design API one-button state-machine policy.

Do not extract API submit/poll/fetch yet.
