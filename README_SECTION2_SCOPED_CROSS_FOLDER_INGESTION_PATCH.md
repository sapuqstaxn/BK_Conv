# Book Pipeline 3.4.8.5 — Section 2 Scoped Cross-Folder Ingestion Patch

This patch completes the next Section 3 checkpoint after the ReturnObject coverage patch.

## Core corrections

- Section 3 return coverage is now explicitly scoped by the Section 2 upload scheme:
  - `01_plan/upload_manifest.csv`
  - `02_upload_queue/**/<expected chunk PDF>`
- A missing return is only API-retryable when the local upload PDF still exists.
- If the return is missing and the upload PDF is also missing, coverage reports `blocked_missing_upload_pdf` instead of recommending API.
- Web/client/API folder labels are compatibility hints only.
- `03_return_inbox/incoming/`, `web/`, `client/`, `api/`, and `raw/` are scanned by content shape.
- Web ZIPs are transport wrappers. Inner `.md` / `.json` files become observations individually.
- The compact Streamlit coverage UI no longer shows `recommended_action`.

## New / changed commands

```powershell
python book_pipeline.py section3-return-status --project "<PROJECT>"
python book_pipeline.py section3-reupload-queue --project "<PROJECT>"
```

New bounded API run wrapper:

```powershell
python book_pipeline.py mineru-api-run --project "<PROJECT>" --scope upload-queue --poll-rounds 12 --poll-interval 10 --fetch-complete
python book_pipeline.py mineru-api-run --project "<PROJECT>" --scope return-coverage-missing --poll-rounds 12 --poll-interval 10 --fetch-complete
```

`return-coverage-missing` selects only coverage gaps that still have Section 2 upload PDFs available.

`mineru-api-submit` now defaults to `--max-files 180`, capped at 199, because MinerU API requests support fewer than 200 files. Older manual/upload-queue batch sizing is unchanged.

## Cross-folder discovery

Preferred manual fallback:

```text
03_return_inbox/incoming/
```

But the scanner also accepts legacy locations:

```text
03_return_inbox/web/
03_return_inbox/client/
03_return_inbox/api/
03_return_inbox/raw/
```

Classification is content-based:

```text
folder containing full.md          -> full_evidence folder
ZIP containing full.md             -> full_evidence ZIP
single .md                         -> web Markdown observation
single .json                       -> web JSON observation
ZIP containing only .md/.json      -> per-member web observations
```

The parent folder name is not semantic authority.

## UI changes

The Streamlit Section 3 coverage table shows only compact high-stakes columns:

```text
upload_index
chunk_id
current_return_status
best_source_adapter
upload_pdf_status
```

It warns when missing/failed/partial/running items exist and shows success only when all expected upload chunks pass return coverage.

Full debugging stays in:

```text
07_reports/section3_upload_scope_summary.csv
07_reports/section3_upload_coverage.csv
07_reports/section3_reupload_queue.csv
07_reports/section3_return_groups.csv
07_reports/section3_return_objects.csv
07_reports/section3_exceptions.csv
```

The old selected-return upload widgets are retained only under a collapsed legacy compatibility expander. The preferred path is to drop returns into `03_return_inbox/incoming/` and refresh coverage.

## Validation

Expected local validation:

```powershell
python -m py_compile book_pipeline.py book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

This patch adds tests for:

- cross-folder incoming client folder detection,
- missing return plus missing Section 2 upload PDF blocking API recommendation,
- web ZIP member-level JSON observation,
- API failed chunk selection.
