# Section 3 Return Stewardship + Patch Corridor Patch

Version: `3.4.8.9-architecture.14`

This patch adds a report-only return stewardship layer and patch corridor
candidate reports.

Run:

```bash
python book_pipeline.py section3-return-stewardship --project <project>
```

Optional:

```bash
python book_pipeline.py section3-return-stewardship --project <project> --refresh-status
python book_pipeline.py section3-return-stewardship --project <project> --refresh-practice --refresh-preview
```

Outputs:

```text
07_reports/section3_return_stewardship_map.csv
07_reports/section3_registered_return_coverage.csv
07_reports/section3_patch_corridor_candidates.csv
07_reports/section3_manual_return_deposit_candidates.csv
07_reports/section3_external_orphan_adoption_deferred.csv
07_reports/section3_return_stewardship_summary.csv
```

Safety boundary:

```text
mutation_allowed = no
token_spend_allowed = no
apply_allowed = no
```

The package uses the Manager-safe overlay shape with `VERSION.json` at archive
root.
