# Architecture.17 — Append-only Patch Staging Ledger

Architecture.17 introduces the first durable patch corridor movement. It records
a patch intention in an append-only plan ledger while keeping all project-state
apply gates closed.

## Principle

A staged patch is not an applied patch.

```text
candidate report
  -> explicit confirmation
  -> append staged-intention event
  -> validate candidate/source drift
  -> preview future re-entry and rollback
  -> apply remains unavailable
```

The durable form is:

```text
01_plan/section3_patch_stage_events.csv
```

Generated reports may be regenerated, but ledger events are retained. A stage is
abandoned by appending an `abandoned` event; the original staged event is never
deleted or edited.

## Enabled patch families

Architecture.17 only stages:

```text
status_override_candidate
manual_return_deposit_candidate
```

They remain separate because they mediate different changes.

A status override would later change system interpretation. Its staged event
records the target field, observed value, proposed value, and rollback value.

A manual return deposit would later change material evidence availability. Its
staged event records the registered candidate, source reference, source
fingerprint/metadata observation, and future destination surface. The source is
not copied, extracted, renamed, or registered.

Report conflicts, evidence cleanup, duplicate cleanup, and outside-register
orphan adoption are not stageable patch families in Architecture.17.

## Commands

Refresh derived staging reports:

```bash
python book_pipeline.py section3-patch-staging-ledger --project <project>
```

Stage a current status-override candidate:

```bash
python book_pipeline.py section3-patch-stage \
  --project <project> \
  --candidate-id PC00001 \
  --proposed-value missing \
  --reason-code manual_debug_reclassification \
  --confirm-stage
```

Stage a manual return deposit intention:

```bash
python book_pipeline.py section3-patch-stage \
  --project <project> \
  --candidate-id MD00001 \
  --source-artifact <existing-file-or-directory> \
  --reason-code user_supplied_registered_return \
  --confirm-stage
```

Abandon a staged intention without removing history:

```bash
python book_pipeline.py section3-patch-abandon \
  --project <project> \
  --stage-id PS00001 \
  --reason-code logic_fixed_upstream \
  --confirm-abandon
```

## Derived reports

```text
07_reports/section3_patch_staging_register.csv
07_reports/section3_patch_stage_validation.csv
07_reports/section3_patch_reentry_preview.csv
07_reports/section3_patch_staging_summary.csv
```

The validation surface blocks a stage when:

```text
candidate row disappeared
candidate meaning changed
manual source disappeared
manual source fingerprint changed
required status/rollback fields are missing
patch type is not enabled
stage was abandoned
```

Candidate and source drift must never silently rebind a staged intention.

## Re-entry preview

The re-entry preview names future apply families but does not implement them:

```text
future_status_override_apply_not_implemented
future_manual_return_deposit_apply_not_implemented
```

It records preconditions, re-entry chain, and rollback plan. Every row keeps:

```text
project_state_mutation_allowed = no
token_spend_allowed = no
apply_allowed = no
```

## Mutation boundary

Architecture.17 permits one narrow mutation:

```text
append a confirmed event to the patch staging ledger
```

It does not permit:

- changing chunk/status reports
- copying or depositing a return
- extracting or normalizing a return
- editing historical reports
- moving, deleting, cleaning, or adopting evidence
- executing API operations
- spending tokens
- applying a staged patch

## Feedback into rehearsal and logic

Staged and abandoned patterns remain connected to coverage/normalization
practice and tested classification logic. Repeated user-assistant patch patterns
should become tests and automatic logic fixes before they become broad apply
automation.

## Durable handles

```text
S3-LH-061 a staged intention is not an applied project-state change
S3-LH-062 abandonment appends history instead of deleting the staged record
S3-LH-063 status overrides and manual deposits require separate apply/rollback families
S3-LH-064 candidate or source drift blocks future apply review
S3-LH-065 repeated staged patch patterns feed rehearsal and tested logic fixes
```
