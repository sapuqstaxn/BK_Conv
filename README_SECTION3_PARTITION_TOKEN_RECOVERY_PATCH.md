# Book Pipeline 3.4.8.8 — Section 3 partition/token/recovery patch

This patch stabilizes the new Section 3 boundary:

```text
Section 2 = virtual book structure.
Section 3 = physical MinerU exchange layer.
```

## Main changes

- Adds Section 3-owned MinerU upload partition creation.
- Keeps the physical `02_upload_queue/` path for compatibility, but treats it as Section 3-owned.
- Adds quality-based per-PDF chunk sizing:
  - noisy: target 20 / max 40 pages
  - moderate: target 40 / max 80 pages
  - pristine: target 60 / max 100 pages
- Adds API request batching around total pages, default target 200 pages/request.
- Corrects MinerU local batch upload request cap to 50 files/request.
- Adds current-token page budget support: convert only the chunks that fit the current token budget.
- Adds trial API mode: one chunk closest to a target page count.
- Adds API task state, page coverage, and recovery-class reports.
- Splits recovery classes: normalize pending, download refetch, same-chunk retry, split required, upload PDF rebuild required.
- Updates Streamlit with upload partition controls, API run preview, token/page budget controls, and full report buttons.

## New commands

Create Section 3 upload partitions:

```powershell
python book_pipeline.py section3-build-upload-partitions --project "<PROJECT>" --quality moderate --overwrite
```

Preview API token/campaign/request batches without uploading:

```powershell
python book_pipeline.py section3-api-plan --project "<PROJECT>" --scope trial --trial-target-pages 80
python book_pipeline.py section3-api-plan --project "<PROJECT>" --scope upload-queue --token-page-budget 500
```

Run a bounded API trial chunk:

```powershell
python book_pipeline.py mineru-api-run --project "<PROJECT>" --scope trial --poll-rounds 12 --poll-interval 10 --fetch-complete
```

Run only chunks that fit the current token page budget:

```powershell
python book_pipeline.py mineru-api-run --project "<PROJECT>" --scope upload-queue --token-page-budget 500 --target-pages-per-api-batch 200
```

Recover coverage gaps:

```powershell
python book_pipeline.py mineru-api-run --project "<PROJECT>" --scope return-coverage-missing --poll-rounds 12 --poll-interval 10 --fetch-complete
```

## New reports

Planning and partition reports:

```text
01_plan/section3_partition_profile.json
01_plan/section3_upload_partition_plan.csv
07_reports/section3_upload_partition_risk.csv
01_plan/section3_api_token_registry.csv
01_plan/section3_api_campaign_plan.csv
01_plan/section3_token_chunk_assignments.csv
01_plan/section3_api_request_batch_plan.csv
01_plan/section3_api_request_batch_chunks.csv
```

Recovery reports:

```text
07_reports/section3_api_task_state.csv
07_reports/section3_api_page_coverage.csv
07_reports/section3_api_recovery_classes.csv
07_reports/section3_api_run_preview.csv
```

## Key rule

API success is layered:

```text
task done
→ result URL exists
→ ZIP downloaded
→ ZIP opens
→ required files exist
→ observed page coverage is complete
→ normalized/evidence adopted
```

Do not treat one layer as full success.

## Validation

Validated with:

```text
python -m py_compile book_pipeline.py book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

40 tests passed in the patch worktree.
