# Book Pipeline 3.4.8.9-architecture.17

## Scope

Architecture.17 adds a durable append-only patch-staging ledger for the two
registered patch families already prepared by Architecture.14:

- status override intentions
- manual return deposit intentions

It does not add patch apply.

## Added

```text
book_pipeline_core/sections/section3_conversion_exchange/patch_staging.py
01_plan/section3_patch_stage_events.csv (created per project only when staging)
07_reports/section3_patch_staging_register.csv
07_reports/section3_patch_stage_validation.csv
07_reports/section3_patch_reentry_preview.csv
07_reports/section3_patch_staging_summary.csv
```

Commands:

```text
section3-patch-staging-ledger
section3-patch-stage
section3-patch-abandon
```

## Safety

A stage requires explicit confirmation. Status overrides record observed,
proposed, and rollback values. Manual deposit intentions record and validate an
existing source without copying it. Candidate/source drift blocks the stage.
Abandonment appends an event and retains the original record.

No status, return artifact, evidence, report, API state, or token budget is
changed. No apply command exists.

## Packaging

The install package uses the Manager-safe overlay form with root
`VERSION.json`, explicit required files/deposits, and no enclosing repository
folder.
