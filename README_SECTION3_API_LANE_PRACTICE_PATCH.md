# Section 3 API Lane Practice Patch

Version: `3.4.8.9-architecture.13`

This patch adds Architecture.13: a report-only API lane practice surface.

## Command

```bash
python book_pipeline.py section3-api-lane-practice --project <project>
```

Optional preview refresh:

```bash
python book_pipeline.py section3-api-lane-practice --project <project> --refresh-preview
```

## Outputs

```text
07_reports/section3_api_lane_practice.csv
07_reports/section3_api_lane_practice_summary.csv
07_reports/section3_api_lane_debug_questions.csv
```

## Mode split

```text
rehearsal:
  fixed movement pattern is known enough to repeat safely as a report row

debugging:
  situated/manual investigation is still needed before route fixation
```

## Safety boundary

No apply behavior is added. The patch does not submit, poll, fetch, refetch,
retry, reupload, normalize, move evidence, adopt orphans, clean duplicates,
delete/update reports destructively, enforce timeout policy, or spend tokens.

## Manager package shape

This package should be installed as an overlay with `VERSION.json` at archive
root. Do not use a nested repo snapshot as the Manager install package.
