---
assistant_shelf:
  shelf_kind: architecture_doc
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: "3.4"
  version: "3.4.8.9-architecture.7"
  default_selected: true
  review_status: current
  physical_path: docs/architecture/architecture_7_classifier_integration_plan.md
  logical_path: app_context/docs/architecture/architecture_7_classifier_integration_plan.md
---

# Architecture.7 classifier integration plan

## Stem

Architecture.6 created pure state classifiers, but the existing Section 3 report
builders still carried inline state decisions. Architecture.7 begins integration
without moving commands or trusting incomplete legacy API recovery behavior.

## Branch

Implemented `legacy_row_adapters.py` as a compatibility layer:

```text
legacy row dicts
→ explicit state axes
→ RecoveryDecision
→ legacy-compatible report values
```

The adapter preserves current CSV column names and old external labels where
needed.

Examples:

```text
CoverageState.MISSING may still report as "unknown" in old page coverage CSV.
RecoveryClass.REPARTITION_REQUIRED reports as "section3_repartition_required".
RecoveryClass.API_RETRY_REQUIRES_CONFIRMATION reports as "api_retry_same_chunk".
```

This is intentional. External report labels are compatibility outputs until a
future schema migration.

## Boundaries

Architecture.7 touches:

```text
section3_write_api_task_state_report
section3_write_api_page_coverage_report
section3_write_api_recovery_classes_report
```

Architecture.7 does not touch:

```text
API submit/poll/fetch
one-button API state machine
Streamlit UI
normalization behavior
legacy upload adoption
external/ad-hoc adoption
file movement/renaming
```

## Open policy gaps

This patch records but does not solve:

```text
active API task timeout policy
download pending termination policy
done-without-result-url follow-up policy
missing return reupload-then-download orchestration
```

These are not safe to infer from the old code.

## Return

Future patches can safely target a narrow state decision because the old row →
explicit state adapter is now tested.
