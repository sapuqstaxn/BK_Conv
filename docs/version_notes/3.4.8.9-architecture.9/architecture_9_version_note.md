# Version note — 3.4.8.9-architecture.9

## Patch

`section3_api_upload_workflow_plan_contract_patch`

## Base

`3.4.8.9-architecture.8`

## Summary

Adds pure Section 3 API upload-workflow planning contracts. This pins the
big-loop / small-loop / execution-pass vocabulary before a state-machine layer is
allowed to recommend actions.

## Added

```text
book_pipeline_core/sections/section3_conversion_exchange/api_upload_workflow.py
book_pipeline_core/sections/section3_conversion_exchange/api_upload_workflow_policy.py
tests/test_section3_api_upload_workflow.py
tests/test_section3_api_upload_workflow_policy.py
docs/architecture/architecture_9_api_upload_workflow_plan_contract.md
docs/investigations/3.4/section3_api_workflow_handles.md
docs/investigations/3.4/section3_api_workflow_handles.json
```

## Updated

```text
book_pipeline.py
book_pipeline_core/sections/section3_conversion_exchange/__init__.py
book_pipeline_core/sections/section3_conversion_exchange/CONTRACT.md
docs/investigations/3.4/section3_legacy_assumption_handles.md
docs/investigations/3.4/section3_legacy_assumption_handles.json
VERSION.json
```

## Non-goals

No network calls, no mutation, no UI change, no report schema change, no timeout
policy, and no automatic continuation after failed/pending API batches.

## Return

This patch keeps operations and workflow foundations separate from changing
state judgement. Architecture.10 can build the non-mutating state-machine
recommendation contract on top of architecture.8 operation handles and
architecture.9 workflow contracts.
