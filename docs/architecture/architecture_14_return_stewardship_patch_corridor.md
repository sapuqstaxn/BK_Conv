# Architecture.14 — Return Stewardship and Patch Corridor Map

Architecture.14 adds a report-only stewardship layer after API lane practice and
before any apply command. It is designed for the moment when a user-assistant
temporary fix may be needed, but the fix must be recorded before it changes
status, evidence, or generated reports.

## Principle

Changing state without a record makes the project messy. A patch should enter
through a corridor:

```text
observe obstruction
classify registered return state
emit candidate row
record evidence required
name the re-entry chain
keep apply disabled
```

The candidate row is not the patch. It is the stable form that makes a future
patch reviewable, repeatable, and promotable into automation if the pattern
recurs.

## Scope

Architecture.14 covers registered Section 3 return stewardship:

- return coverage boundary
- normalization boundary
- evidence stewardship boundary
- old report stewardship boundary
- manual return deposit candidates
- status override candidates
- external orphan/adoption deferral handles

It does not implement cleanup, adoption, or patch apply.

## Registered missing returns are not external orphans

Architecture.14 separates two cases:

```text
registered missing / failed / not-there return:
  already has chunk id, upload index, upload queue identity, and system nomenclature

external orphan/adoption candidate:
  outside the register and not safe to attach without future naming/report work
```

Registered missing returns can appear in the patch corridor as manual deposit or
status override candidates. External orphan/adoption rows are deferred.

## Reports

The command:

```bash
python book_pipeline.py section3-return-stewardship --project <project>
```

writes:

```text
07_reports/section3_return_stewardship_map.csv
07_reports/section3_registered_return_coverage.csv
07_reports/section3_patch_corridor_candidates.csv
07_reports/section3_manual_return_deposit_candidates.csv
07_reports/section3_external_orphan_adoption_deferred.csv
07_reports/section3_return_stewardship_summary.csv
```

Optional refresh flags:

```bash
--refresh-status
--refresh-practice
--refresh-preview
```

The refresh flags regenerate existing report-only/status surfaces. They do not
apply a patch.

## Patch corridor states

Architecture.14 only emits:

```text
observed
candidate
```

It reserves later states for future versions:

```text
staged
applied
verified
promoted_to_logic_fix
abandoned
```

## Candidate types

```text
status_override_candidate
manual_return_deposit_candidate
coverage_proof_review_candidate
normalization_retry_candidate
report_conflict_review_candidate
evidence_duplicate_review_candidate
external_orphan_adoption_deferred
```

A status override candidate changes system interpretation later. A manual return
deposit candidate changes material evidence availability later. Architecture.14
keeps those separate.

## Non-mutation contract

Every Arch.14 row keeps:

```text
mutation_allowed = no
token_spend_allowed = no
apply_allowed = no
```

Architecture.14 must not:

- change chunk status
- apply overrides
- manually deposit returns
- move/delete evidence
- clean duplicates
- adopt orphans
- edit generated reports in place
- submit/poll/fetch/refetch/retry/reupload/normalize
- spend tokens

## Feedback into practice

Patch corridor rows name `section3_api_lane_practice.csv` as the rehearsal
feedback target. If a patch pattern repeats, the fix should be promoted into the
practice/debugging logic before an apply command is added.
