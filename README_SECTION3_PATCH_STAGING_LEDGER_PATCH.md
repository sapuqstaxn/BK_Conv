# Section 3 Architecture.17 Patch Staging Ledger Patch

This overlay adds a confirmed, append-only staging ledger for status-override
and manual-return-deposit intentions.

Install through AppUpdate Manager using the overlay package. The archive has
`VERSION.json` at its root.

After installation:

```bash
python book_pipeline.py section3-patch-staging-ledger --project <project>
python -m unittest tests.test_section3_patch_staging -v
```

Staging changes only `01_plan/section3_patch_stage_events.csv` and regenerates
derived staging reports. It never applies the proposed patch.
