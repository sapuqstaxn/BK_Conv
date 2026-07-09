---
assistant_shelf:
  shelf_kind: version_context
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: 3.4
  version: 3.4.8.9-architecture.12
  default_selected: true
  review_status: current
  physical_path: docs/version_notes/3.4.8.9-architecture.12/architecture_12_version_note.md
---

# 3.4.8.9-architecture.12 — Architecture.12 lane movement mediation map

## Summary

Adds a pure Section 3 lane movement mediation layer. The patch records API-lane
initial upload, recovery, and shared background movement as fixed code/report
surfaces rather than as checklist labels.

The principle carried into code is:

```text
Using the word "labour" does not produce the movement.
The movement has to be practiced and recorded as fixed code surfaces.
The labour can change, while the mediating form under obstruction is more stable.
```

## Added

```text
book_pipeline_core/sections/section3_conversion_exchange/lane_mediation.py
tests/test_section3_lane_mediation.py
docs/architecture/architecture_12_lane_mediation_map.md
docs/version_notes/3.4.8.9-architecture.12/architecture_12_version_note.md
```

## New report-only CLI surface

```text
python book_pipeline.py section3-lane-mediation-map --project <project>
```

Writes:

```text
07_reports/section3_lane_mediation_map.csv
07_reports/section3_mediating_forms.csv
07_reports/section3_lane_services.csv
```

## Boundary

No command queue, automatic retry, refetch/reupload apply, normalization apply,
evidence move, duplicate cleanup, report update/delete apply, timeout
enforcement, or token spend is added.
