# MinerU API Evidence Patch — trial implementation

This patch builds on the 3.4.2 chapter-source/storage cleanup line and adds an API-first MinerU return path without removing the manual web/client fallback.

## Principle change

Old assumption:

```text
full.md + referenced images = useful return
PDF/JSON/debug files = deadweight
```

New assumption:

```text
full.md + referenced images = clean assembly layer
PDF/JSON/layout/span/content-list files = durable evidence/debug/provenance layer
```

`04_normalized_mineru` remains the lean assembly layer. MinerU ZIP returns and extracted evidence stay under `03_return_inbox/api`.

## New CLI workflow

```powershell
set MINERU_API_TOKEN=...
python book_pipeline.py mineru-api-submit --project "<PROJECT>" --limit 2 --dry-run
python book_pipeline.py mineru-api-submit --project "<PROJECT>" --limit 2
python book_pipeline.py mineru-api-poll --project "<PROJECT>"
python book_pipeline.py mineru-api-fetch --project "<PROJECT>"
python book_pipeline.py normalize-api-returns --project "<PROJECT>" --overwrite
python book_pipeline.py index-mineru-evidence --project "<PROJECT>"
python book_pipeline.py refresh-manifest --project "<PROJECT>"
python book_pipeline.py assembly-order-init --project "<PROJECT>" --overwrite
python book_pipeline.py assemble --project "<PROJECT>" --overwrite
```

Use `--limit` for a trial. Use `--only-missing` to avoid resubmitting rows that are already done/normalized.

## Identity mapping

MinerU API `data_id` is set from the canonical upload name:

```text
upload_manifest.csv chunk_id
→ MinerU data_id
→ API batch result data_id
→ 03_return_inbox/api/<api_batch_id>/<data_id>/
→ 04_normalized_mineru/<data_id>/
```

This avoids relying on noisy manual download filenames.

## New commands

### `mineru-api-submit`

Submits upload queue PDFs using the standard signed-upload API flow.

Important options:

```powershell
--token-env MINERU_API_TOKEN
--model-version vlm
--language en
--is-ocr auto|true|false
--enable-formula auto|true|false
--enable-table auto|true|false
--limit 2
--only-missing
--dry-run
```

Reports:

```text
07_reports/mineru_api_jobs.csv
03_return_inbox/api/<local_submit_id>/api_batch_request.json
03_return_inbox/api/<local_submit_id>/api_batch_response.json
```

### `mineru-api-poll`

Polls API batch ids from `mineru_api_jobs.csv`.

Reports:

```text
07_reports/mineru_api_results.csv
03_return_inbox/api/<api_batch_id>/api_batch_result.json
```

### `mineru-api-fetch`

Downloads each completed `full_zip_url`, preserves `original_return.zip`, extracts it, and writes API metadata.

Output shape:

```text
03_return_inbox/api/<api_batch_id>/<data_id>/
  original_return.zip
  _mineru_api_meta.json
  extracted/
    full.md
    images/
    *_model.json
    *_middle.json
    *_content_list.json
    *_layout.pdf
    *_span.pdf
```

Report:

```text
07_reports/mineru_api_fetch_report.csv
```

### `normalize-api-returns`

Copies only `full.md` and Markdown-referenced images to the clean normalized layer:

```text
04_normalized_mineru/<data_id>/
  <data_id>.md
  images/
  _mineru_evidence.json
```

Evidence remains in `03_return_inbox/api`.

Reports:

```text
07_reports/api_normalize_report.csv
07_reports/api_asset_map.csv
07_reports/api_missing_images.csv
07_reports/api_unused_images.csv
```

### `index-mineru-evidence`

Indexes evidence files into assistant-readable CSV reports:

```text
07_reports/mineru_evidence_index.csv
07_reports/mineru_image_inventory.csv
07_reports/mineru_page_block_inventory.csv
07_reports/mineru_possible_issues.csv
```

Use `--include-client` to also index client return folders under `03_return_inbox/client`.

### `inspect-mineru-evidence`

Writes a focused Markdown summary for one chunk:

```powershell
python book_pipeline.py inspect-mineru-evidence --project "<PROJECT>" --chunk 001__pages_p0001-p0200__pristine
```

Output:

```text
07_reports/MINERU_EVIDENCE_<chunk>.md
```

## Storage cleanup correction

`cleanup-client-returns` now preserves client PDF/JSON evidence by default.

Default:

```powershell
python book_pipeline.py cleanup-client-returns --project "<PROJECT>"
```

Targets only images not referenced by `full.md`.

Explicit evidence deletion:

```powershell
python book_pipeline.py cleanup-client-returns --project "<PROJECT>" --remove-pdf-json --apply
```

Use that only after evidence has been indexed/preserved elsewhere.

## Streamlit updates

The MinerU returns tab now includes:

```text
MinerU API dry-run plan
Submit upload queue to API
Poll API batches
Fetch API ZIP returns
Normalize API returns
Index MinerU evidence
Inspect evidence chunk
```

Manual web/client return import remains available as fallback.

## Validation run

```text
python -m py_compile book_pipeline.py
python -m py_compile book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

The test suite includes local ZIP simulation for API fetch/normalize/evidence indexing. It does not call the live MinerU API.


## 3.4.4 provenance trace rebase

This rebase adds `trace-mineru-evidence` on top of the 3.4.3 API/evidence trial branch. It keeps API fetch/normalize/evidence indexing and adds Markdown-to-MinerU/PDF provenance review outputs. It also includes the bbox list fix found during client-return testing.
