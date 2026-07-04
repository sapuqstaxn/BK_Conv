# Return Shape Auto-Detection Patch

Version: 3.4.7

## Why

The 3.4.6 line made the API path usable, but still had a practical split:

```text
API evidence returns were handled by normalize-api-returns.
Client evidence returns were still mostly handled by normalize-client.
Web returns were handled by web Markdown logic.
```

The user observed that the real distinction is not the folder label. The real distinction is the **package shape**.

## New rule

Classify MinerU returns by contents:

```text
Full/evidence return:
  contains full.md
  and usually images/, JSON evidence, source PDF, HTML, layout/span/debug files

Web Markdown return:
  contains one or more .md files
  does not contain full.md
  may arrive as a loose MD or web ZIP

Raw/orphan:
  no recognized full.md or Markdown return shape
```

## What changed

- `inspect_zip_return_kind()` now reports content counts:
  - `has_full_md`
  - `md_count`
  - `json_count`
  - `evidence_json_count`
  - `image_count`
  - `pdf_count`
  - `html_count`
  - `has_images_dir`
- ZIPs with `full.md` plus evidence are classified as `full_evidence_zip`.
- Full/evidence ZIPs are extracted into the evidence-preserving inbox:

```text
03_return_inbox/api/<data_id>/
  original_return.zip
  _mineru_api_meta.json
  extracted/
    full.md
    images/
    *.json
    *.pdf
```

- Full/evidence folders are copied to the evidence-preserving inbox by default.
- `normalize-api-returns` now scans both:

```text
03_return_inbox/api
03_return_inbox/client
```

by default, using:

```text
--in-dir "03_return_inbox/api;03_return_inbox/client"
```

- `discover-inbox` and `return-identity-scan` now include `03_return_inbox/api`.
- Web ZIPs without `full.md` still use the web Markdown path.
- Raw/orphan files are quarantined instead of guessed.

## Commands

Normalize full/evidence returns regardless of whether they came from API or client shape:

```powershell
python book_pipeline.py normalize-api-returns --project "<PROJECT>" --overwrite
```

Ingest and normalize mixed returns:

```powershell
python book_pipeline.py ingest-returns --project "<PROJECT>" --source "<RETURN_FOLDER_OR_ZIP>" --kind auto --normalize --overwrite
```

Force a full/evidence ZIP into the API/evidence path:

```powershell
python book_pipeline.py ingest-returns --project "<PROJECT>" --source "<RETURN.zip>" --kind api --overwrite
```

Web Markdown ZIPs still work as auto:

```powershell
python book_pipeline.py ingest-returns --project "<PROJECT>" --source "<WEB_RETURN.zip>" --kind auto --overwrite
```

## Design note

This patch intentionally avoids optimizing around “orphan” renamed files. Orphans are copied to `03_return_inbox/raw` for now. They can be reintroduced later once the scheme has better controls.

## Validation

Added:

```text
tests/test_return_shape_autodetect.py
```

Covers:

- Full evidence ZIP goes to the evidence-preserving path.
- `normalize-api-returns` scans both API and client full-return folders.
- Web ZIP without `full.md` remains a web package.

Run:

```powershell
python -m py_compile book_pipeline.py
python -m py_compile book_pipeline_milestone3_4_pipeline_app.py
python -m py_compile launcher.py
python -m unittest discover -s tests -v
```
