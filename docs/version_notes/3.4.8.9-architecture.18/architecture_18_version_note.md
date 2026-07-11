# Book Pipeline 3.4.8.9-architecture.18

## Change

Adds a report-only **Registered Stewardship Transition Preview** for Section 3.

The patch consumes Architecture.14–17 report surfaces and emits distinct
cleanup-family and registered-adoption-family proposals. It separates
visibility, authority, evidence, workflow re-entry, location, and material
effects instead of reducing stewardship to a single eligibility flag.

## New command

```bash
python book_pipeline.py \
  section3-stewardship-transition-preview \
  --project <project>
```

Optional upstream refresh flags:

```text
--refresh-return-stewardship
--refresh-return-practice
--refresh-evidence-risk
--refresh-patch-staging
```

## New reports

```text
07_reports/section3_stewardship_transition_preview.csv
07_reports/section3_stewardship_transition_debug_questions.csv
07_reports/section3_stewardship_transition_summary.csv
```

## Core guarantees

- one subject may carry several proposed movements;
- content fingerprints do not define subject identity;
- correspondence does not prove evidence;
- evidence does not prove coverage;
- coverage does not prove normalization;
- normalization does not grant workflow re-entry;
- material-removal review requires preservation obligations;
- contradictory and unknown relations enter debugging;
- proposal basis fingerprints record current source state for future drift
  comparison;
- no stage, mutation, or apply authority exists.

## Non-goals

No cleanup, deletion, relocation, authority retirement, return deposit,
normalization, status change, API action, token spend, external orphan
registration, adoption apply, or patch apply is added.

## Collaboration practice

Architecture.18 is the first close trial of the in-conversation
scientist–architect–engineer–developer–tester community. The architecture note
records how each practice changed the common artifact before implementation
was fixed.

## Packaging

The install archive uses the Manager-safe overlay shape with `VERSION.json` at
archive root and no enclosing repository directory.
