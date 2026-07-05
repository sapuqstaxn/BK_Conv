# 3.4.8 Active Evidence Layout Patch

This patch changes full API/client return normalization from a duplicated-source model to an active evidence-package model.

## Design correction

The original return ZIP is the reversible checkpoint. The extracted return should not become a permanent passive duplicate tree by default. Instead, full/evidence returns are promoted into the normalized chunk folder as the active working package:

```text
04_normalized_mineru/<chunk_id>/
  <chunk_id>.md
  images/
  evidence/
    json/
    images/
    evidence_manifest.json
    image_evidence_inventory.csv
    original_return.zip
```

The goal is not to keep every intermediate artifact forever. The goal is to investigate the actual package, preserve enough reversibility, and write compact inventories that help decide what is worth reviewing.

## New storage layout config

Each project can now control role directories through:

```text
01_plan/project_storage_layout.json
```

Create/reset it:

```powershell
python book_pipeline.py storage-layout-init --project "<PROJECT>"
```

Inspect resolved roles:

```powershell
python book_pipeline.py storage-layout-status --project "<PROJECT>"
```

Important default roles include:

```text
api_return_dir        03_return_inbox/api
client_return_dir     03_return_inbox/client
normalized_dir        04_normalized_mineru
reports_dir           07_reports
```

Chunk-level paths are also configurable under `chunk_layout`.

## Active evidence normalization

Updated command:

```powershell
python book_pipeline.py normalize-api-returns --project "<PROJECT>" --overwrite
```

New options:

```powershell
--storage-mode promote|copy
--image-scope referenced-evidence|referenced-only|candidates|all
--image-name-mode compact|preserve
--image-ref-sources md,json,html
--no-keep-original-zip
--cleanup-source-extracted
--write-debug-rename-map
```

Default behavior:

```text
storage_mode      promote
image_scope       referenced-evidence
image_name_mode   compact
image_ref_sources md,json,html
keep original zip yes, when present
debug rename map  off
```

## Image evidence inventory

New per-chunk file:

```text
evidence/image_evidence_inventory.csv
```

It focuses on the role and review value of the image, not the old long file name.

Important columns:

```text
chunk_id
image_id
current_path
usage_bucket
candidate_kind
source_ref_kind
source_refs
page_idx
block_id
bbox
width
height
aspect_ratio
file_size_bytes
hash_short
keep_decision
review_status
reason
```

Examples:

```text
usage_bucket:
  markdown_asset
  evidence_only
  omitted_noise

candidate_kind:
  equation_or_expression
  table_candidate
  diagram_candidate
  qed_or_tiny_symbol
  logo_or_repeated_noise
  unknown
```

Images referenced by Markdown are copied into the active chunk `images/` folder. Images referenced by JSON/HTML or kept as evidence candidates are copied into `evidence/images/`. JSON/HTML files are rewritten into `evidence/json/` without creating huge `.bak` files.

## Streamlit changes

The existing MinerU API section was updated rather than duplicated:

- `Normalize full/evidence returns` became `Normalize/promote evidence returns`.
- Added controls for storage mode, image scope, image name mode, ref sources, original ZIP, and extracted-source cleanup.
- `Token / storage status` now also writes `project_storage_layout_status.csv`.
- The API/evidence reports expander now includes `api_normalize_report.csv` and `project_storage_layout_status.csv`.

## Future optimization notes

- The current classifier is intentionally heuristic. It uses reference source, JSON block type, dimensions, aspect ratio, and file size. Real projects should guide refinements.
- Repeated logo/watermark detection should eventually use hash frequency across chunks/books.
- If `--cleanup-source-extracted` is enabled, source extraction cleanup only happens when `original_return.zip` exists and the source is under the API return role.
- Old-name/new-name path logging remains optional because the long original names are usually not useful for review and can be storage noise.
- `index-mineru-evidence` and `trace-mineru-evidence` now also see active normalized/evidence packages, but deeper OCR-assistant evidence mapping is still a later layer.

## Validation

```powershell
python -m py_compile book_pipeline.py
python -m py_compile book_pipeline_milestone3_4_pipeline_app.py
python -m py_compile launcher.py
python -m unittest discover -s tests -v
```

Expected: all tests pass.


## Follow-up 3.4.8.1

See `README_EXISTING_PROJECT_EVIDENCE_MIGRATION_PATCH.md` for old-project evidence adoption and JSON backup cleanup.
