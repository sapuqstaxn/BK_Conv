---
assistant_shelf:
  shelf_kind: version_context
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: 3.4
  version: 3.4.8.9-architecture.13
  default_selected: true
  review_status: current
  physical_path: docs/version_notes/3.4.8.9-architecture.13/architecture_13_version_note.md
---

# 3.4.8.9-architecture.13 — API lane practice surface

## Summary

Adds a pure Section 3 API lane practice layer. The patch turns recovery preview
rows into report-only practice rows with two modes:

```text
rehearsal = known route can be repeated through fixed mediating forms
debugging = situated investigation must remain open before route fixation
```

This carries the user correction that recording movement too rigidly can trap
manual debugging. Rehearsal records repeatable patterns; debugging protects
states where the action does not fit yet.

## Added

```text
book_pipeline_core/sections/section3_conversion_exchange/api_lane_practice.py
tests/test_section3_api_lane_practice.py
docs/architecture/architecture_13_api_lane_practice.md
docs/version_notes/3.4.8.9-architecture.13/architecture_13_version_note.md
README_SECTION3_API_LANE_PRACTICE_PATCH.md
```

## New command

```text
python book_pipeline.py section3-api-lane-practice --project <project>
python book_pipeline.py section3-api-lane-practice --project <project> --refresh-preview
```

The command writes:

```text
07_reports/section3_api_lane_practice.csv
07_reports/section3_api_lane_practice_summary.csv
07_reports/section3_api_lane_debug_questions.csv
```

## Boundary

Architecture.13 remains report-only. It does not submit, poll, fetch, refetch,
retry, reupload, normalize, move evidence, clean duplicates, adopt orphans,
delete reports, enforce timeout policy, or spend tokens.

All practice rows write:

```text
mutation_allowed = no
token_spend_allowed = no
```

## Packaging note

Use the old/safe overlay package shape for Manager installs:

```text
VERSION.json at archive root
required_files explicit
assistant_shelf_deposits explicit
no nested repo snapshot as install package
```

This carries the Arch.12 manager dock lesson into S3-LH-045.
