# Section 3 Evidence and Report Risk Register Patch

Version: `3.4.8.9-architecture.16`

This overlay adds report-only evidence stewardship, report lineage, conflict,
and cleanup-risk classification.

Run:

```bash
python book_pipeline.py section3-evidence-report-risk-register --project <project>
```

The command never deletes, moves, archives, rewrites, stages, or applies an
evidence/report change. Cleanup candidates are review records only.
