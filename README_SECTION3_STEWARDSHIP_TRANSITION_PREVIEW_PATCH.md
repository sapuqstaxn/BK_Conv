# Section 3 Stewardship Transition Preview Patch

Version: `3.4.8.9-architecture.18`

This overlay adds a report-only preview of registered stewardship transitions.

## Install shape

The archive is an overlay package:

```text
VERSION.json
book_pipeline.py
book_pipeline_core/
docs/
tests/
```

`VERSION.json` is at archive root. Do not wrap the package in
`BookPipelineRepo/`.

## Run

```bash
python book_pipeline.py \
  section3-stewardship-transition-preview \
  --project <project>
```

The command reads existing Architecture.14–17 reports and writes:

```text
07_reports/section3_stewardship_transition_preview.csv
07_reports/section3_stewardship_transition_debug_questions.csv
07_reports/section3_stewardship_transition_summary.csv
```

Optional upstream refreshes are explicit:

```bash
python book_pipeline.py \
  section3-stewardship-transition-preview \
  --project <project> \
  --refresh-return-stewardship \
  --refresh-return-practice \
  --refresh-evidence-risk \
  --refresh-patch-staging
```

## Boundary

This patch previews distinct stewardship movements. It does not stage, mutate,
apply, clean, deposit, normalize, change authority, or adopt outside-register
material.
