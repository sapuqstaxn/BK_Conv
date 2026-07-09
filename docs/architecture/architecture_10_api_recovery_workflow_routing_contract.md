---
assistant_shelf:
  shelf_kind: architecture_doc
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: "3.4"
  version: "3.4.8.9-architecture.10"
  default_selected: true
  review_status: current
  physical_path: docs/architecture/architecture_10_api_recovery_workflow_routing_contract.md
  logical_path: app_context/docs/architecture/architecture_10_api_recovery_workflow_routing_contract.md
---

# Architecture 10 — API Recovery Workflow Routing Contract

## Stem

Architecture.9 pinned down the simple upload workflow: token/page accommodation,
request-batch grouping, and submit/poll/fetch execution route. Architecture.10
does not automate recovery. It adds a pure routing contract that maps observed
state axes to fixed operation handles while keeping incomplete policy visible.

The pressure is that incomplete states are not a new workflow by themselves.
They are routing cases over stable operations.

## Branch

Architecture.10 adds:

```text
api_recovery_workflow.py
return_nomenclature_gate.py
```

The recommendation shape is:

```text
task/artifact/coverage/normalization state
→ workflow option
→ operation handles
→ automation gate
→ return nomenclature gate
→ reason code / handles
```

Workflow options:

```text
status_only
continue_upload_selected
poll_selected
fetch_and_normalize_selected
refresh_downloads_selected
retry_conversions_selected
reupload_selected
normalize_selected
manual_review_selected
policy_missing
```

Automation gates:

```text
none
manual_review_required
token_confirmation_required
timeout_policy_missing
source_pdf_required
recovery_route_missing
nomenclature_review_required
```

Return nomenclature states:

```text
canonical
legacy_alias
missing_project_identity
missing_chunk_identity
retry_revision_ambiguous
return_kind_ambiguous
wrong_project
unparseable
unknown
```

Key route examples:

```text
done + result URL + no local ZIP
→ fetch_and_normalize_selected

bad/invalid local ZIP
→ refresh_downloads_selected
→ no token retry

failed task
→ retry_conversions_selected
→ token_confirmation_required

active task with age but no timeout policy
→ poll_selected
→ timeout_policy_missing

missing return with upload PDF
→ policy_missing
→ recovery_route_missing

valid manual/client return
→ normalize_selected
→ no API task lineage required
```

## Danger-zone declaration

Touched section: Section 3 conversion_exchange.

Shared artifacts touched: none mutated.

Other sections affected: no downstream Section 4/5 behavior change.

Schemas changed: no existing report schema changed.

Mutation functions changed: no.

CLI/UI behavior changed: no.

Dry-run/report behavior: no new default report; only pure row helpers for future
preview reports.

Tests proving safety: import smoke, full unittest suite, wrapper parity tests,
recovery-routing tests, return-nomenclature-gate tests.

## Return

Architecture.10 makes the incomplete API state field visible without changing
runtime behavior. It prepares a later dry-run preview report where each chunk can
show:

```text
observed state
recommended workflow option
blocking gate
nomenclature state
canonical target candidate
handle IDs
```

This patch does not implement one-button API, timeout termination, retry policy,
reupload orchestration, or any rename/migration.
