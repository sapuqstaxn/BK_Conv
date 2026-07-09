---
assistant_shelf:
  shelf_kind: architecture_doc
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: 3.4
  version: 3.4.8.9-architecture.13
  default_selected: true
  review_status: current
  physical_path: docs/architecture/architecture_13_api_lane_practice.md
---

# Architecture.13 — Section 3 API Lane Practice Surface

Status: active architecture note  
Scope: Section 3 conversion exchange, API lane upload/recovery planning  
Boundary: report-only practice rows; no apply command, token spend, retry,
reupload, refetch, normalize, evidence mutation, cleanup, adoption, timeout
enforcement, or destructive report update.

## Stem

Architecture.12 recorded the stable mediating forms that carry Section 3
movement under old/new practice overlap.

Architecture.13 makes that map touch actual recovery-preview rows without
pretending that every state already fits a fixed route.

```text
rehearsal:
  repeat a known movement pattern through fixed operation handles

debugging:
  preserve situated investigation when the pattern does not fit yet
```

The new surface is called "practice" because it contains both.

## Why practice has two modes

A fixed rehearsal row is useful only when the route is truly stable enough to
repeat. It lets the project record success/failure patterns and eventually
offload remembered procedure into code.

But manual debugging movement is also real work. When the row is unclear,
blocked, contradictory, or dependent on a human observation, the system must not
force it into a false fixed pattern.

```text
A debug row may graduate into rehearsal later.
A rehearsal row must not pretend to explain a state it cannot carry.
```

## New report surfaces

```text
07_reports/section3_api_lane_practice.csv
07_reports/section3_api_lane_practice_summary.csv
07_reports/section3_api_lane_debug_questions.csv
```

`section3_api_lane_practice.csv` is the main row surface. It maps each recovery
preview row into:

```text
practice_mode
confidence
workflow_option
operations
movement_ids
mediating_forms_present
mediating_forms_missing
failure_pattern_code
success_pattern_code
next_safe_action
next_debugging_question
mutation_allowed
token_spend_allowed
manual_review_required
```

`section3_api_lane_debug_questions.csv` is intentionally separate. It protects
manual/debugging investigation from being hidden inside a route table.

## Rehearsal mode

A rehearsal row is allowed when the preview row has a known route, fixed
operation handles, stable gates, and no mutation/token permission in the practice
surface.

Example pattern:

```text
workflow_option = fetch_and_normalize_selected
operations = fetch_selected;normalize_selected
movement_ids = api_acquire_return_artifacts;api_normalize_selected_returns
practice_mode = rehearsal
confidence = stable
mutation_allowed = no
token_spend_allowed = no
```

Rehearsal does not execute anything. It says the movement pattern is known enough
to be practiced and reported.

## Debugging mode

A debugging row is used when any of these are true:

```text
operation handle is missing or unknown
preview profile hides route operations
token confirmation is required
recovery policy is missing
nomenclature/adoption identity is unresolved
artifact or coverage state needs human interpretation
preview/practice boundary appears contradictory
```

Debugging rows require a `next_debugging_question`. The question is a
report-level prompt for the operator or future UI, not an executable command.

## Manager packaging carry-forward

The Arch.12 manager dock issue showed that a successful smoke test is not proof
that installation staged real files. Architecture.13 therefore keeps the safe
overlay shape:

```text
VERSION.json at archive root
changed files at archive root-relative paths
assistant_shelf_deposits explicit
required_files explicit
no nested repo snapshot as an install package
```

This is recorded as S3-LH-045.

## New handles

```text
S3-LH-042 movement rehearsal binds actual project state to repeatable mediating forms before apply exists
S3-LH-043 debugging mode protects situated investigation from premature route fixation
S3-LH-044 debug rows may graduate into rehearsal but must not be forced into fixed automation
S3-LH-045 successful smoke test is not installation proof unless package staged real file changes
```
