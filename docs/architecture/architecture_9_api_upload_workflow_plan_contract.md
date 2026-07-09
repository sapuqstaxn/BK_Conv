# Architecture.9 — Section 3 API Upload Workflow Planning Contracts

Status: implemented foundation patch  
Version: `3.4.8.9-architecture.9`  
Base: `3.4.8.9-architecture.8`

## Stem

The API lane has relatively fixed operations, but the judgement layer is still
unstable. Upload planning has a known shape:

```text
big loop: assign chunks to token/page capacity
small loop: group assigned chunks into <=50 file / target-page request batches
execution pass: submit, poll, fetch
```

The incomplete part is not the batching mechanics. It is the policy question of
what to do after failed, pending, or missing batches.

## Branch

Architecture.9 adds pure contracts only:

```text
book_pipeline_core/sections/section3_conversion_exchange/
  api_upload_workflow.py
  api_upload_workflow_policy.py
```

These modules define:

```text
ApiUploadLoopRole
ApiUploadGate
ApiUploadBatchingPolicy
UploadWorkflowChunk
ApiUploadWorkflowPlan
UploadLaneWorkflowContract
TokenPoolItem
token accommodation helpers
request-batch grouping helpers
```

The lane collaboration contract is explicit:

```text
API lane:
  uses token budget
  system owns middle states

planned manual lane:
  can share partition and batching plan
  does not use API token state
  human owns middle states

external adoption lane:
  postponed until adoption contract
```

## Boundary

Architecture.9 does not:

```text
submit API files
poll API tasks
fetch ZIPs
retry conversions
refetch downloads
normalize returns
continue after failed batches
define timeout policy
change existing reports
change Streamlit UI
```

## Handles

New handles are recorded in both the main Section 3 handle ledger and the
dedicated workflow-handle file:

```text
docs/investigations/3.4/section3_legacy_assumption_handles.md
docs/investigations/3.4/section3_legacy_assumption_handles.json
docs/investigations/3.4/section3_api_workflow_handles.md
docs/investigations/3.4/section3_api_workflow_handles.json
```

## Return

Architecture.9 makes upload workflow visible without making it authoritative.
The next safe unit is the API state-machine recommendation contract, which may
recommend among operation handles only after these workflow contracts are stable.
