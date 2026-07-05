# Book Pipeline 3.4.8.6 — API Artifact Validation Patch

## Purpose

This patch fixes a high-stakes Section 3 coverage bug: a MinerU API task/result URL or downloaded ZIP is now treated as transport success only, not as a usable return.

A return is not counted as safe/available until the API artifact has been checked for:

- ZIP opens successfully
- ZIP is non-empty
- expected Markdown (`full.md`) is present
- JSON evidence is present
- extracted `full.md` exists when normalization still depends on extracted contents

## New / updated reports

```text
07_reports/section3_api_artifact_audit.csv
07_reports/section3_upload_coverage.csv
07_reports/section3_reupload_queue.csv
07_reports/section3_exceptions.csv
```

New coverage columns include:

```text
api_task_status
api_result_url_status
api_zip_status
api_zip_size_bytes
api_zip_member_count
api_zip_required_files_status
api_zip_error_code
```

## Key statuses

```text
return_available
  A usable return is present.

return_transport_only
  API says done or a ZIP exists, but the artifact is not yet verified/extracted.

return_partial_api_artifact
  ZIP opens and has Markdown but is missing JSON evidence.

failed
  API task failed, ZIP is invalid/degenerate, or ZIP is missing Markdown.
```

## Streamlit UI

The compact Section 3 coverage table now includes `api_zip_status` and treats transport-only/degenerate API artifacts as attention items.

The two bounded API-run buttons now trigger a browser notification when the command finishes:

- Run API from Section 2 upload queue
- Run API for missing/failed coverage

Notifications require browser permission. On Windows they appear through the browser/Windows notification system when permission is granted.

## Validation

```text
python -m py_compile book_pipeline.py book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

Expected: all tests pass.
