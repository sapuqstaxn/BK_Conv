# Provenance Trace Patch 3.4.4

This trial patch adds a MinerU evidence-acquisition command that creates a best-effort provenance map from `full.md` back to MinerU JSON records and, optionally, PDF text/crops.

## New command

```powershell
python book_pipeline.py trace-mineru-evidence --project "<PROJECT>"
```

Default scan:

```text
03_return_inbox/api/**/full.md
```

Useful variants:

```powershell
python book_pipeline.py trace-mineru-evidence --project "<PROJECT>" --input "path/to/mineru_return.zip" --overwrite
python book_pipeline.py trace-mineru-evidence --project "<PROJECT>" --input "path/to/mineru_return_folder"
python book_pipeline.py trace-mineru-evidence --project "<PROJECT>" --chunk "001__pages" --include-client
python book_pipeline.py trace-mineru-evidence --project "<PROJECT>" --chunk "001__pages" --pdf-text --render-crops --pdf "00_source_pdf/source.pdf"
```

## Outputs

For each traced return:

```text
07_reports/provenance/<data_id>/
  source_blocks.jsonl
  markdown_map.jsonl
  anomalies.jsonl
  anomalies.md
  page_summary.jsonl
  full.debug.md
  crops/                 # only when --render-crops is used
```

Also:

```text
07_reports/provenance/trace_summary.jsonl
```

## What each output means

- `source_blocks.jsonl`: normalized records from MinerU JSON files. It tries to collect page, block, line, span, bbox, text, type, and source file.
- `markdown_map.jsonl`: best-effort mapping from non-empty `full.md` lines to likely JSON source records.
- `anomalies.jsonl`: machine-readable review queue.
- `anomalies.md`: human-readable review queue.
- `page_summary.jsonl`: per-page counts.
- `full.debug.md`: original Markdown with hidden source comments above matched lines.

## Matching method

The first version uses:

```text
exact match
substring match
token-indexed fuzzy match
```

Each mapping gets:

```text
match_confidence
match_method
page_idx
bbox
source_file
source_text
```

This is a review-preparation tool, not an automatic correction system.

## Optional PDF evidence

When `--pdf-text` is used, the command tries to extract native PDF text from the matched bbox.

When `--render-crops` is used, the command renders crop images for flagged mapped regions.

Coordinate handling records whether bboxes were treated as raw PDF units or scaled from 0-1000 style coordinates.

## Current limits

- Markdown-to-source matching is best-effort and confidence-scored.
- MinerU JSON schemas vary by version; this first version uses tolerant recursive extraction.
- Crops require PyMuPDF and a source PDF.
- It does not rewrite/correct Markdown.

## Tests

```powershell
python -m py_compile book_pipeline.py
python -m py_compile book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

The included tests create synthetic MinerU-style folders/ZIPs and verify trace outputs.


## 3.4.5 follow-up

See `README_EVIDENCE_AVAILABILITY_TOKEN_PATCH.md` for evidence availability reporting and MinerU token UX/tracking updates.
