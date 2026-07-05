# Book Pipeline 3.4.8.7 — API Refetch Before Retry Patch

## Purpose

This patch fixes a Section 3 API recovery gap discovered after 3.4.8.6.

A MinerU task can report `done` and provide `full_zip_url`, while the local downloaded
`original_return.zip` is invalid, truncated, degenerate, missing Markdown, or not extracted.
That state is not a conversion retry yet. It is first a transport/artifact recovery case.

## Main principle

```text
API poll success + full_zip_url = remote result exists
local ZIP/extraction usable      = local artifact verified
```

When the API has already produced a `full_zip_url`, the recovery order is now:

```text
1. Clear the local degenerate ZIP/extracted tree for the affected chunk.
2. Re-download from the existing full_zip_url.
3. Re-extract and re-run Section 3 artifact validation.
4. Only true missing/task-failed chunks proceed to API re-submission.
```

## Changed commands

### mineru-api-run --scope return-coverage-missing

Now performs a refetch-first recovery pass.

```powershell
python book_pipeline.py mineru-api-run --project "<PROJECT>" --scope return-coverage-missing --fetch-complete
```

For coverage gaps, it now:

```text
- refetches API_ZIP_* rows that have an existing full_zip_url
- does not inherit the generic "Only missing API rows" UI checkbox
- submits only true missing/API-task-failed chunks after refetch
```

### mineru-api-fetch

New options:

```powershell
python book_pipeline.py mineru-api-fetch --project "<PROJECT>" --chunks "<CHUNK_ID>" --overwrite --clear-degenerate
```

Options:

```text
--chunks
  Fetch/refetch only selected chunk_id/data_id rows.

--clear-degenerate
  Delete existing local original_return.zip and extracted/ tree for selected chunks
  before downloading again.
```

`mineru-api-fetch` can now use `api_full_zip_url` from `upload_manifest.csv` as a fallback
when `mineru_api_results.csv` is missing or stale.

## Queue behavior

Rows such as:

```text
API_ZIP_INVALID
API_ZIP_DEGENERATE
API_ZIP_MISSING_MARKDOWN
API_ZIP_NOT_FETCHED
API_ZIP_VALID_NOT_EXTRACTED
API_ZIP_MISSING_JSON
```

now produce an API artifact refetch action when a `full_zip_url` is available.

They are no longer treated as immediate API re-submission candidates.

## Streamlit behavior

The bounded coverage-gap button is now labeled as a refetch/retry operation:

```text
Refetch/retry API for missing/failed coverage
```

It first tries to re-download bad local artifacts, then submits only remaining true missing/task-failed chunks.

## Validation

```text
python -m py_compile book_pipeline.py book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

Expected test count for this patch: 36 tests.
