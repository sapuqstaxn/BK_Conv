# Section 3 Return Coverage + Normalization Practice Patch

Version: `3.4.8.9-architecture.15`

Run:

```bash
python book_pipeline.py section3-return-coverage-normalization-practice --project <project>
```

Optional upstream refresh:

```bash
python book_pipeline.py section3-return-coverage-normalization-practice \
  --project <project> \
  --refresh-stewardship
```

Outputs:

```text
07_reports/section3_return_coverage_normalization_practice.csv
07_reports/section3_return_coverage_proof_practice.csv
07_reports/section3_normalization_practice.csv
07_reports/section3_return_practice_debug_questions.csv
07_reports/section3_return_practice_summary.csv
```

Safety boundary:

```text
staging_allowed = no
mutation_allowed = no
token_spend_allowed = no
apply_allowed = no
```

The package uses the Manager-safe overlay shape with `VERSION.json` at archive
root.
