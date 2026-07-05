# 3.4.5 Evidence Availability + MinerU Token UX Patch

This patch builds on the rebased 3.4.4 provenance trace branch.

## Evidence availability

Every `trace-mineru-evidence` run now writes evidence availability beside the trace output:

```text
07_reports/provenance/<data_id>/evidence_availability.json
07_reports/provenance/<data_id>/evidence_availability.csv
07_reports/provenance/evidence_availability.csv
```

Tracked roles include:

```text
full.md / Markdown
images
source PDF
generic JSON
middle JSON
content_list JSON
content_list_v2 JSON
model JSON
layout JSON
block_list JSON
layout PDF
span PDF
origin HTML
```

This makes stripped Markdown-only packages, full client evidence packages, and API evidence packages obvious before reviewing mappings.

## Token UX correction

The previous Streamlit field was easy to misuse: it asked for an environment variable name, but a user could paste the token value there.

The backend now supports:

```powershell
python book_pipeline.py mineru-api-submit --project "<PROJECT>" --token-env MINERU_API_TOKEN
python book_pipeline.py mineru-api-submit --project "<PROJECT>" --token-value "<TOKEN>"
python book_pipeline.py mineru-api-submit --project "<PROJECT>" --token-file "C:/secure/mineru_token.txt"
```

Recommended local setup remains environment-variable based.

PowerShell current session:

```powershell
$env:MINERU_API_TOKEN = "paste_token_here"
```

PowerShell persistent user variable:

```powershell
[Environment]::SetEnvironmentVariable("MINERU_API_TOKEN", "paste_token_here", "User")
```

Command Prompt current session:

```cmd
set MINERU_API_TOKEN=paste_token_here
```

macOS/Linux current shell:

```bash
export MINERU_API_TOKEN='paste_token_here'
```

If a long token-looking value is passed as `--token-env`, the error message now says that the token value was probably entered in the wrong place.

## Token usage tracking

No raw token is written to project files.

After successful API upload, the project records a local non-secret estimate:

```text
07_reports/mineru_token_usage.csv
07_reports/mineru_token_status.csv
```

Tracked fields include:

```text
token_label
token_hash
submitted_files
submitted_pages
tracked_page_limit
estimated_remaining_pages
expires_on
```

This is only a reminder. MinerU's API documentation states that the precise API requires a Bearer token and describes a 1000-page high-priority quota per account/day, so the MinerU dashboard/API-management page remains authoritative for actual remaining quota.

New command:

```powershell
python book_pipeline.py mineru-api-token-status --project "<PROJECT>"
```

Useful submit options:

```powershell
python book_pipeline.py mineru-api-submit ^
  --project "<PROJECT>" ^
  --token-env MINERU_API_TOKEN ^
  --token-label mineru_token_july_01 ^
  --token-page-limit 1000 ^
  --token-expires-on 2026-10-01 ^
  --limit 2
```

## Streamlit changes

The MinerU API section now has:

```text
Token env var name
Paste token for this run optional
Token label for tracking
Token page reminder limit
Token expires on optional
Token usage status button
```

When a token is pasted in Streamlit, it is passed to the subprocess environment only for that run.

## Validation

```text
python -m py_compile book_pipeline.py
python -m py_compile book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

Current suite: 13 tests passed.
