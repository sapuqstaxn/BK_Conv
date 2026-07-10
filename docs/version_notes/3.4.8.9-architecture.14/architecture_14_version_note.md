# Version note — 3.4.8.9-architecture.14

## Summary

Architecture.14 adds a report-only Section 3 return stewardship and patch
corridor surface. It classifies registered return coverage, normalization,
evidence, and old-report boundaries and emits candidate-only patch rows for
temporary user-assistant fixes.

## Added

- `book_pipeline_core/sections/section3_conversion_exchange/return_stewardship.py`
- `tests/test_section3_return_stewardship.py`
- `docs/architecture/architecture_14_return_stewardship_patch_corridor.md`
- `section3-return-stewardship` CLI command

## New reports

- `07_reports/section3_return_stewardship_map.csv`
- `07_reports/section3_registered_return_coverage.csv`
- `07_reports/section3_patch_corridor_candidates.csv`
- `07_reports/section3_manual_return_deposit_candidates.csv`
- `07_reports/section3_external_orphan_adoption_deferred.csv`
- `07_reports/section3_return_stewardship_summary.csv`

## Boundary

This patch is candidate-only and report-only. It does not apply overrides,
deposit returns, mutate status, move evidence, clean duplicates, adopt orphans,
edit generated reports in place, execute API operations, normalize, or spend
tokens.

## Design notes

The patch corridor records temporary interventions before mutation. Registered
missing/failed/not-there returns remain inside the system register and are not
treated as external orphans. External orphan/adoption is deferred until a future
version defines naming, identity, and report registration.
