# Identity Authority Propagation Patch

This patch builds on the return identity provenance line and makes the identity manifest an authority in the remaining high-risk paths.

## Core rule

The original upload-derived name is semantic identity. Web/client/MinerU names are wrappers around it. Compacted folder and file names are physical storage artifacts only.

## What changed

- Added a central `IdentityAuthority` resolver in `book_pipeline.py`.
- `refresh-manifest` and `status --update-manifest` now refresh return identity before deriving status.
- `find_return_candidate` and `find_normalized_candidate` prefer `01_plan/return_identity_manifest.csv` before legacy filename matching.
- `ingest-selected-returns --skip-existing` now checks identity mappings before guessing from the selected source filename.
- `assembly-order-init` now seeds order from identity first, then falls back to filename/heading regex evidence.
- `assemble` now writes `07_reports/assembly_order_staleness_report.csv` and warns when saved `assembly_order.csv` rows are stale or detached from return identity.
- `assembly_report.csv` and chunk line maps now include identity fields:
  - `identity_upload_name`
  - `identity_upload_index`
  - `identity_page_start`
  - `identity_page_end`
  - `identity_confidence`
  - `stale_order_warning`
- `register-normalized` now updates existing upload-manifest rows by identity before adopting new rows.
- `derive_status_rows` now preserves the semantic `chunk_id` exactly instead of compacting it through `sanitize_name`.

## Streamlit app changes

- MinerU returns tab shows return identity manifest counts and a table expander.
- Assembly tab shows stale/detached assembly-order warnings from `07_reports/assembly_order_staleness_report.csv`.
- Assembly-order init button is now labelled as identity-first.

## Regression tests

Added:

```text
tests/test_identity_authority.py
```

The tests cover:

- Real web/client wrapper names resolving back to upload manifest rows.
- Normalized candidate lookup through identity when physical folder names are compacted.
- Identity-first assembly ordering by upload index.
- Selected-return skip-existing lookup through identity.

Run:

```powershell
python -m unittest discover -s tests -v
```

## Recommended sanity sequence

```powershell
python book_pipeline.py return-identity-scan --project "<PROJECT>"
python book_pipeline.py refresh-manifest --project "<PROJECT>"
python book_pipeline.py assembly-order-init --project "<PROJECT>" --overwrite
python book_pipeline.py assemble --project "<PROJECT>" --overwrite
```

Expected outputs:

```text
01_plan/return_identity_manifest.csv
07_reports/return_identity_resolution.csv
07_reports/pipeline_status.csv
01_plan/assembly_order.csv
07_reports/assembly_order_staleness_report.csv
06_assembled/
07_reports/assembly_report.csv
```

## Deliberately not included

This patch now includes an audit-first client-return cleanup path. Broader duplicate pruning and background Streamlit jobs are still separate future patches.


---

# Follow-up Coherence Patch: Chapter Source Auto-Inspection + Client Return Storage Cleanup

This ZIP also includes the follow-up fix for two issues found after the identity-authority patch.

## 1. Chapter source chooser after skipped inspection

Problem:

```text
Creating a project with inspection skipped produced a quick-start fallback chapter_plan.csv.
Later, the Upload Queue / Chapter Source Chooser could be masked by that placeholder
or fail because pdf_outline.csv / chapter_candidates.csv did not exist.
```

Fix:

- `chapter-plan-source` now runs lightweight PDF inspection on demand when source is `auto`, `detected`, `embedded`, or `merged` and inspection artifacts are missing.
- `auto` no longer lets a one-row `quick_start_fallback` / `fallback` `chapter_plan.csv` mask newly available detected or embedded sources.
- New CLI options:
  - `--inspect-first-pages`
  - `--inspect-toc-score-threshold`
  - `--render-review-pages`
  - `--force-inspect-refresh`
  - `--no-auto-inspect`
- Streamlit now warns when inspection artifacts are missing and offers a `Run/repair PDF inspection now` button.
- Streamlit also exposes `Refresh inspection before building`.

## 2. Client return storage cleanup

Problem:

```text
MinerU client return folders often contain bulky .pdf and .json files that are not
needed after full.md/images exist. Their images/ folder can also contain many image
files not referenced by full.md.
```

Fix:

Added a dry-run-first cleanup command:

```powershell
python book_pipeline.py cleanup-client-returns --project "<PROJECT>"
```

This writes:

```text
07_reports/client_return_storage_cleanup_report.csv
07_reports/client_return_storage_cleanup_summary.csv
```

To apply deletion after reviewing the report:

```powershell
python book_pipeline.py cleanup-client-returns --project "<PROJECT>" --apply
```

Default targets:

```text
- .pdf files inside client return folders containing full.md
- .json files inside client return folders containing full.md
- image files not referenced by full.md
```

Keep controls:

```powershell
python book_pipeline.py cleanup-client-returns --project "<PROJECT>" --keep-pdf-json
python book_pipeline.py cleanup-client-returns --project "<PROJECT>" --keep-unreferenced-images
```

Also added:

```powershell
python book_pipeline.py audit-storage --project "<PROJECT>"
```

This writes:

```text
07_reports/storage_audit_summary.csv
07_reports/client_return_storage_cleanup_report.csv
```

The Streamlit MinerU Returns tab now has:

```text
Audit client return storage
Apply client return cleanup
```

The apply button only targets client return folders under `03_return_inbox/client` that contain `full.md`.

## Additional tests

Added:

```text
tests/test_chapter_source_and_storage_cleanup.py
```

Additional coverage:

- `auto` chapter source skips a placeholder quick-start fallback when detected rows exist.
- Client return cleanup dry-run preserves files.
- Client return cleanup apply deletes only `.pdf`, `.json`, and images not referenced by `full.md`.
- Referenced images remain in place.


## Follow-up: MinerU API evidence trial

See `README_MINERU_API_EVIDENCE_PATCH.md` for the API-first ingestion and evidence-preservation trial patch.
