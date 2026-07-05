# Existing Project Evidence Migration / Cleanup Patch

Version: 3.4.8.1  
Base: 3.4.8 active evidence layout patch

## Purpose

3.4.8 introduced the active evidence layout for new API/client full returns:

```text
04_normalized_mineru/<chunk>/
  <chunk>.md
  images/
  evidence/
    json/
    images/
    evidence_manifest.json
    image_evidence_inventory.csv
    original_return.zip
```

This patch adds a safe adoption path for older projects that may still contain:

```text
04_normalized_mineru/<chunk>/original_return/
03_return_inbox/api/<batch>/<data_id>/extracted/
*.json.bak*
*.json.bak_before_image_compact
*.json.bak_before_direct_image_rename
```

## Key policy

Do not delete first. Audit, plan, apply, then clean safe duplicates.

```text
Migration is not normalization.
Migration is a reversible adoption plan for old projects.
```

## New commands

### Audit existing evidence storage

```powershell
python book_pipeline.py audit-evidence-storage --project "<PROJECT>"
```

Writes:

```text
07_reports/evidence_storage_audit.csv
```

It detects:

```text
- JSON backup duplicates
- old original_return directories under normalized chunks
- API extracted source directories
- client full-return source directories
```

### Adopt old evidence into active layout

Dry-run:

```powershell
python book_pipeline.py adopt-evidence-layout --project "<PROJECT>"
```

Apply:

```powershell
python book_pipeline.py adopt-evidence-layout --project "<PROJECT>" --apply
```

Writes:

```text
07_reports/evidence_layout_migration_plan.csv
```

When applying, it copies old JSON/PDF/HTML evidence into the active evidence layout and writes an evidence manifest.

### Cleanup duplicate evidence backups

Dry-run:

```powershell
python book_pipeline.py cleanup-evidence-duplicates --project "<PROJECT>"
```

Apply:

```powershell
python book_pipeline.py cleanup-evidence-duplicates --project "<PROJECT>" --apply
```

Optional API extracted source cleanup:

```powershell
python book_pipeline.py cleanup-evidence-duplicates --project "<PROJECT>" --include-extracted --apply
```

Writes:

```text
07_reports/evidence_duplicate_cleanup_report.csv
```

## Safety rule

A JSON backup duplicate is marked safe to delete only when at least one of these is true:

```text
- the adjacent original JSON exists;
- an original_return.zip checkpoint exists nearby;
- an active evidence manifest exists for the chunk.
```

Unsafe rows are reported but not deleted.

## Important code change

The old client image compactor no longer creates `.bak_before_image_compact` backups for JSON files. It still backs up `full.md` before rewriting Markdown references, but JSON reference rewrites now rely on:

```text
- original_return.zip when available;
- active evidence layout;
- compact migration reports;
```

instead of duplicating large JSON files.

## Streamlit UI

The MinerU returns/API section now has safe existing-project controls:

```text
Audit evidence storage
Plan evidence layout adoption
Apply evidence layout adoption
Dry-run duplicate cleanup
```

The reports expander now shows:

```text
evidence_storage_audit.csv
evidence_layout_migration_plan.csv
evidence_duplicate_cleanup_report.csv
```

## Validation

```text
python -m py_compile book_pipeline.py
python -m py_compile book_pipeline_milestone3_4_pipeline_app.py
python -m py_compile launcher.py
python -m unittest discover -s tests -v
```

The patch adds:

```text
tests/test_evidence_migration_cleanup.py
```
