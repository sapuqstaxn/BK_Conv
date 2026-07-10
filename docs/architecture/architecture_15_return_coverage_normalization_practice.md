# Architecture.15 — Return Coverage and Normalization Practice

Architecture.15 adds a report-only practice layer between return stewardship and
future patch staging/apply work. It rehearses how registered return evidence
proves coverage and whether a return is ready for normalization.

## Principle

A return being present is not the same as page coverage being proven, and a
manual return deposit candidate is not deposited evidence.

Architecture.15 keeps these axes separate:

```text
registered/material return evidence
page coverage evidence
normalization readiness
manual-deposit candidate linkage
contradictory or unclear proof
```

The practice rows record repeatable success/failure patterns without forcing
contradictory state into a fixed route.

## Inputs

The command reads existing reports only:

```text
section3_return_stewardship_map.csv
section3_upload_coverage.csv
section3_return_objects.csv
section3_api_page_coverage.csv
section3_api_artifact_audit.csv
section3_manual_return_deposit_candidates.csv
section3_patch_corridor_candidates.csv
```

A refresh option may regenerate Architecture.14 stewardship inputs. It does not
apply any candidate.

## Command

```bash
python book_pipeline.py section3-return-coverage-normalization-practice --project <project>
```

Optional upstream refresh:

```bash
python book_pipeline.py section3-return-coverage-normalization-practice \
  --project <project> \
  --refresh-stewardship
```

The existing status/practice/preview refresh flags may be passed through the
stewardship writer when needed.

## Reports

```text
07_reports/section3_return_coverage_normalization_practice.csv
07_reports/section3_return_coverage_proof_practice.csv
07_reports/section3_normalization_practice.csv
07_reports/section3_return_practice_debug_questions.csv
07_reports/section3_return_practice_summary.csv
```

## Rehearsal and debugging

Known states remain rehearsal rows, including:

```text
coverage and normalization complete
registered return ready for normalization rehearsal
registered missing return linked to a manual-deposit candidate
transport-only, partial, failed, or waiting return patterns
```

Debugging mode is used when proof is contradictory or cannot be classified. For
example, a registered row must not be treated as successful merely because
normalized evidence exists if page coverage is explicitly truncated.

## Manual deposit boundary

Architecture.15 may link a registered chunk to
`section3_manual_return_deposit_candidates.csv`, but records:

```text
manual_deposit_evidence_status = candidate_only_not_deposited_evidence
```

It does not copy, extract, rename, validate, or register a deposited artifact.
Those movements require a later staged ledger and explicit confirmation.

## Normalization practice boundary

Normalization practice rows name stable contracts:

```text
input:
  registered chunk identity
  accepted return nomenclature
  required markdown/full.md
  return metadata or JSON

output:
  canonical normalized chunk
  coverage proof report
  evidence manifest
```

The contracts are rehearsed only. No legacy normalization function is called.

## Non-mutation contract

Every Architecture.15 row keeps:

```text
staging_allowed = no
mutation_allowed = no
token_spend_allowed = no
apply_allowed = no
```

Architecture.15 must not:

- deposit or move returns
- apply status or coverage overrides
- extract or normalize files
- edit historical reports in place
- move/delete evidence
- clean duplicates
- adopt external orphans
- submit, poll, fetch, refetch, retry, or reupload
- enforce timeout policy
- spend tokens

Repeated success/failure/debug patterns feed future logic fixes through recorded
practice rows rather than silent manual report edits.
