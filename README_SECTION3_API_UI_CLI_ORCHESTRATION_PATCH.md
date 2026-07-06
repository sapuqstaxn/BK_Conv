# Book Pipeline 3.4.8.9-pre.1 — Section 3 API/UI/CLI orchestration patch

This patch intentionally lands before the legacy upload adoption work.

```text
Section 2 = virtual book structure.
Section 3 = physical MinerU exchange layer.
```

## Scope

- Section 3 API planning, upload, refetch, retry, and Streamlit controls.
- No Section 4 image classification changes.
- No final assembly changes.
- No manager app changes.
- No legacy adoption rewrite yet.

## Main changes

- Adds `section3_api_orchestration.py` as the module-local home for token-pool planning logic.
- Adds multi-token page-budget allocation without splitting a PDF chunk across tokens.
- Keeps old single-token planning behavior for existing commands.
- Groups token allocations into API request batches around 200 pages/request, with the existing 240-page soft cap and 50-file cap.
- Adds separated CLI/UI actions:
  - upload Section 3 partitions, token-consuming
  - refetch completed ZIP downloads, not token-consuming
  - retry failed conversions, token-consuming and confirmation-gated
- Reclassifies MinerU-end conversion failure as source-PDF/partition inspection work by default.
- Reclassifies successful MinerU conversion with incomplete/bad/missing local return as download transport recovery first.
- Adds half-candidate refetch planning and manual-review gating for a single chunk that still fails after repeated refetch attempts.
- Moves long MinerU API knobs into an Advanced Streamlit tab/expander.
- Adds a page-range handle report for future legacy adoption using chunk names such as `..._p0001-p0040_...`.

## New module

```text
section3_api_orchestration.py
```

This module is report-oriented and network-free. It never stores raw token values.

## New commands

Initialize or update a token-pool CSV row:

```powershell
python book_pipeline.py section3-api-token-pool-init --project "<PROJECT>" --token-alias tok_a --token-env MINERU_API_TOKEN_A --page-limit 1000 --page-budget-this-run 900 --enabled yes
```

Preview partition upload allocation across the token pool:

```powershell
python book_pipeline.py section3-api-plan --project "<PROJECT>" --scope upload-queue --token-pool 01_plan/section3_api_token_pool.csv
```

Run upload from Section 3 partitions:

```powershell
python book_pipeline.py section3-api-run-upload-partitions --project "<PROJECT>" --token-pool 01_plan/section3_api_token_pool.csv --fetch-complete
```

Refetch completed ZIP downloads without spending token budget:

```powershell
python book_pipeline.py section3-api-refetch-downloads --project "<PROJECT>" --half-candidate-pages --max-refetch-attempts 2
```

Retry failed conversions only after explicit confirmation:

```powershell
python book_pipeline.py section3-api-retry-conversions --project "<PROJECT>" --token-pool 01_plan/section3_api_token_pool.csv --confirm-conversion-retry --fetch-complete
```

## New / updated reports

```text
01_plan/section3_api_token_pool.csv
01_plan/section3_api_token_registry.csv
01_plan/section3_api_campaign_plan.csv
01_plan/section3_token_chunk_assignments.csv
01_plan/section3_api_request_batch_plan.csv
01_plan/section3_api_request_batch_chunks.csv
07_reports/section3_api_run_preview.csv
07_reports/section3_api_refetch_plan.csv
07_reports/section3_chunk_page_range_handles.csv
```

## Token rules

```text
upload partitions = consumes token
retry failed conversion = consumes token and needs confirmation
refetch completed ZIP = does not consume token
normalize/promote evidence = does not consume token
```

A token-pool row with `page_budget_this_run = 0` is disabled for upload planning. This preserves old single-token CLI behavior while making token pools explicit and safe.

## Recovery rules

```text
MinerU task failed
→ inspect base PDF and downscale/repartition first
→ retry only after user confirmation

MinerU task succeeded but local ZIP/return is missing, bad, or incomplete
→ classify as download transport recovery
→ refetch first without spending token
→ refetch about half candidate pages per pass when requested
→ if one chunk fails repeated refetch attempts, stop and flag manual review
```

## Future legacy-adoption handle

The patch writes:

```text
07_reports/section3_chunk_page_range_handles.csv
```

This is only a handle for the later legacy adoption pass. It records whether chunk IDs or PDF names contain a stable page range pattern such as:

```text
..._p0001-p0040_...
```

No legacy adoption behavior is changed in this patch.

## Validation

Validated with:

```text
python -m py_compile book_pipeline.py book_pipeline_milestone3_4_pipeline_app.py section3_api_orchestration.py
python -m unittest discover -s tests
```

44 tests passed in the patch worktree.
