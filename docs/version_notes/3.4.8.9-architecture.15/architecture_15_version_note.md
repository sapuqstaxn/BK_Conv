# Version note — 3.4.8.9-architecture.15

## Summary

Architecture.15 adds report-only return coverage and normalization practice. It
separates registered/material return evidence from page coverage proof, rehearses
normalization input/output contracts, and sends contradictory proof to debugging.

## Added

- `book_pipeline_core/sections/section3_conversion_exchange/return_coverage_normalization_practice.py`
- `tests/test_section3_return_coverage_normalization_practice.py`
- `docs/architecture/architecture_15_return_coverage_normalization_practice.md`
- `section3-return-coverage-normalization-practice` CLI command

## New reports

- `07_reports/section3_return_coverage_normalization_practice.csv`
- `07_reports/section3_return_coverage_proof_practice.csv`
- `07_reports/section3_normalization_practice.csv`
- `07_reports/section3_return_practice_debug_questions.csv`
- `07_reports/section3_return_practice_summary.csv`

## Boundary

This patch is report-only. It does not stage/apply patch candidates, deposit
returns, normalize files, mutate status, edit historical reports, move evidence,
clean duplicates, adopt external orphans, execute API operations, or spend
tokens.

Manual return deposit candidates are recorded as possible future evidence, never
as already deposited evidence.
