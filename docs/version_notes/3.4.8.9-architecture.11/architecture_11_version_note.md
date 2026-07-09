# Version Note — 3.4.8.9-architecture.11

## Stem

Architecture.11 adds a dry-run Section 3 API recovery workflow preview while
keeping the volatile state-decision layer patchable.

## Branch

Added:

```text
book_pipeline_core/sections/section3_conversion_exchange/api_recovery_preview_profiles.py
book_pipeline_core/sections/section3_conversion_exchange/api_recovery_preview.py
```

Added command:

```text
section3-api-recovery-preview
```

The command writes advisory reports only:

```text
07_reports/section3_api_recovery_workflow_preview.csv
07_reports/section3_api_recovery_workflow_preview_summary.csv
```

Added profile handles:

```text
prototype_safe
observe_only
routing_experiment
```

Added handles:

```text
S3-LH-037 dry-run recovery preview is advisory, not a command queue
S3-LH-038 state-decision presentation must remain switchable and patchable
S3-LH-039 recovery workflow routing profiles are prototype surfaces
```

## Return

No recovery action is executed. No file rename, evidence movement, retry,
refetch, reupload, timeout enforcement, or token-spending behavior is added.
