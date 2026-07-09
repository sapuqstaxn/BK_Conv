---
shelf_kind: architecture_doc
stage: "3.4"
version: "3.4.8.9-architecture.8"
default_selected: true
review_status: current
physical_path: docs/architecture/architecture_8_api_workflow_operations_contract_plan.md
logical_path: app_context/docs/architecture/architecture_8_api_workflow_operations_contract_plan.md
---

# Architecture.8 — Section 3 API Workflow Operations Contract

## Stem

The API lane is approaching the one-button workflow zone, but the old state
judgement is incomplete. Pending jobs, missing returns, bad ZIPs, failed
conversions, manual returns, refetch, retry, and reupload do not yet form a safe
single state-machine route.

The stable part is different: the operations are relatively fixed.

```text
status
submit selected chunks
poll selected tasks
fetch selected returns
refetch selected downloads
retry selected conversions
reupload selected chunks
normalize selected returns
build reupload queue
```

Architecture.8 therefore defines what operations exist before deciding when they
should run.

## Branch

### Added modules

```text
book_pipeline_core/sections/section3_conversion_exchange/
  api_workflow_operations.py
  chunk_selection.py
  legacy_api_operation_adapters.py
```

### Operation contract

Each operation declares:

```text
legacy command surface
mutation level
token-spending risk
confirmation requirement
source-PDF requirement
explicit chunk-selection requirement
dry-run availability
danger-zone handles
```

Architecture.8 does not execute operations.

### Chunk selection contract

Supported now:

```text
1
1,3,5
1-4
qedcalc__chunk__003__p0081-p0120__api__r01
003__mineru_p0081-p0120__moderate
```

Not supported yet:

```text
all_failed
all_missing
all_refetchable
all_pending_too_long
```

Those are state-derived selectors and must wait for the state-machine preview.

### One-button implication

"One button" should not mean one universal button that tries to cover every
state. It should mean a manageable named workflow option, such as:

```text
status_only
fetch_and_normalize_selected
refresh_downloads_selected
retry_conversions_selected
reupload_selected
```

These are contracts only in architecture.8. UI routing and state recommendations
come later.

## Danger-zone declaration

```text
Touched section:
  Section 3 conversion_exchange

Shared artifacts touched:
  none

Other sections affected:
  none directly

Schemas changed:
  no existing report schema changes

Mutation functions changed:
  no

Dry-run/report behavior:
  no new default reports

Compatibility:
  old individual commands/buttons remain behavior authority
  architecture.8 only maps them to stable operation handles

Tests:
  tests/test_section3_api_workflow_operations.py
  tests/test_section3_chunk_selection.py
```

## Return

Architecture.8 separates less-changing operations from more-changing state
judgement.

Next safe unit:

```text
Architecture.9:
  API state-machine contract
  recommendations only
  uses architecture.8 operation handles as possible actions
  no mutation
```
