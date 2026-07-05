# Book Pipeline 3.4.8.4 — Unified ReturnObject Ingestion Patch

## Purpose

Section 3 now treats a MinerU return as a logical state for one expected upload chunk, not as one ZIP/folder/file. Web, client, and API returns are discovered as observations and rolled up against `01_plan/upload_manifest.csv`.

## Main changes

- Adds compact Section 3 return coverage:
  - `07_reports/section3_upload_coverage.csv`
  - `07_reports/section3_reupload_queue.csv`
  - `07_reports/section3_return_groups.csv`
  - `07_reports/section3_return_objects.csv`
- Adds commands:
  - `section3-return-status`
  - `section3-reupload-queue`
- Web JSON-only exports are now first-class partial returns.
  - A web ZIP is only a transport wrapper.
  - Inner `.md` / `.json` members become member-level observations.
- Client folder identity now strips suffixes like:
  - `<upload_name>.pdf-a60d25f8-f2c3-4db8-932b-bd4708d03239`
- Adoption is guarded by the upload scheme.
  - When `upload_manifest.csv` exists, unresolved returns are skipped/quarantined rather than silently normalized.
- API submission can target smaller retry sets:
  - `--only-missing`
  - `--retry-failed`
  - `--chunks <chunk_id,...>`

## Important commands

```powershell
python book_pipeline.py section3-return-status --project "<PROJECT>"
python book_pipeline.py section3-reupload-queue --project "<PROJECT>"

python book_pipeline.py ingest-returns --project "<PROJECT>" --source "<RETURN_PATH>" --kind auto --normalize

python book_pipeline.py mineru-api-submit --project "<PROJECT>" --only-missing
python book_pipeline.py mineru-api-submit --project "<PROJECT>" --retry-failed
python book_pipeline.py mineru-api-submit --project "<PROJECT>" --chunks "003__pages_p0401-p0426__pristine"
```

## UI change

The MinerU returns tab now shows only the high-stakes key columns by default:

- `upload_index`
- `chunk_id`
- `current_return_status`
- `recommended_action`

It warns when missing/failed/partial items exist and shows a success prompt when all expected upload chunks pass. Full CSVs can be opened from the UI for debugging.

## No-duplication rule

Return reports remain grouped. They do not list every moved image or repeat full `03_return_inbox` / `04_normalized_mineru` paths line by line.
