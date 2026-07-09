---
assistant_shelf:
  shelf_kind: architecture_doc
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: 3.4
  version: 3.4.8.9-architecture.12
  default_selected: true
  review_status: current
  physical_path: docs/architecture/architecture_12_lane_mediation_map.md
---

# Architecture.12 — Section 3 Lane Movement Mediation Map

Status: active architecture note  
Scope: Section 3 conversion exchange, especially the first/API lane  
Boundary: report-only contracts and CLI surfaces; no execution, retry, refetch,
reupload, normalize, evidence movement, duplicate cleanup, report deletion, or
token spend.

## Stem

Architecture.12 records the movement behind the API lane without pretending that
renaming it as "labour" makes the movement happen.

```text
labour label:
  may change as practice changes

repeatable movement:
  must be captured in fixed, testable code surfaces

mediating form:
  the more stable carrier that lets old practice and new architecture overlap
```

A route is accepted only when the movement can be found again through code/report
forms such as project-scoped identity, page-range partitions, token budget
records, request batch plans, operation handles, task-state reports, return
acquisition records, nomenclature gates, normalization contracts, coverage proof
reports, evidence packages, report registries, and adoption alias records.

## Lanes

```text
API-managed conversion:
  prepare -> token accommodate -> batch -> submit -> observe -> acquire return -> normalize -> prove coverage

planned manual conversion:
  expected slot -> deposited return -> normalize -> prove coverage

external/orphan adoption:
  loose return -> alias/adoption review -> normalize/preserve -> prove coverage
```

The API lane is active. The manual lane is represented as a reuse surface. The
orphan/adoption lane is reserved/postponed so adoption pressure does not leak
into API recovery automation.

## Public surfaces

```text
book_pipeline_core/sections/section3_conversion_exchange/lane_mediation.py
book_pipeline.py section3-lane-mediation-map --project <project>
```

The CLI writes:

```text
07_reports/section3_lane_mediation_map.csv
07_reports/section3_mediating_forms.csv
07_reports/section3_lane_services.csv
```

## Handles added

```text
S3-LH-040:
  labour labels are insufficient unless movement is repeatable in code

S3-LH-041:
  mediating forms are more stable than changing labour descriptions
```

## Return

The next safe patch can use this map to choose one small apply/dry-run surface,
but the map itself must remain a repeatable mediation surface rather than a
mechanical checklist.
