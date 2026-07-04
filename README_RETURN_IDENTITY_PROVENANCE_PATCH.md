# Return Identity Provenance Patch on 3.4.1 page-merge/webzip-order base

This patch adds a first-class return identity/provenance layer.

## Main problem fixed

Physical file/folder names are compacted for path safety, but the original upload-derived name is the semantic carrier of upload index, unit id, page range, and quality. Web/client/MinerU return wrappers preserve that upload name in different noisy forms, but previous logic did not track the mapping strongly enough.

## New durable files

- `01_plan/return_identity_manifest.csv`
- `07_reports/return_identity_resolution.csv`

## New backend command

```powershell
python book_pipeline.py return-identity-scan --project YOUR_PROJECT
```

This scans `03_return_inbox` and `04_normalized_mineru`, then records how return names, wrappers, inner names, and normalized names map back to `upload_manifest.csv`.

## Recognized examples

- `web_MinerU_markdown_012_ch09_p0266-p0283_moderate`
- `MinerU_markdown_020__references__p0444-p0449__moderate_2060645307516727315`
- `MinerU_Batch_Export_0002_004_pages_p0301-p0400_pristine`
- `001__pages_p0001-p0200__pristine.pdf-c63eac22-93b6-4242-a791-8a160e4c241d`

## Behavior

During ingest/normalization, the app now writes return identity rows. Assembly ordering uses the return identity manifest before falling back to filename parsing.


## Superseded by identity authority propagation

For the current fixing patch, also read:

```text
README_IDENTITY_AUTHORITY_PROPAGATION_PATCH.md
```

That follow-up patch keeps this provenance layer and wires `return_identity_manifest.csv` into status, selected-return skip-existing, register-normalized, assembly-order-init, assemble reporting, and stale order warnings.
