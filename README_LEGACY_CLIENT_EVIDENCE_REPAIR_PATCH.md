# Book Pipeline 3.4.8.2 — Legacy Client Evidence Repair Patch

## Purpose

This patch repairs problems found when migrating older client-return projects into the active evidence layout.

The main corrections are:

- MinerU JSON evidence is detected by content, not just by `.json` extension.
- Extensionless JSON-like files produced by older compaction/copy paths are adopted into `evidence/json/`.
- Images referenced by MinerU JSON are copied into `evidence/images/` before source folders are cleaned.
- Folder-style client/original_return sources can be checkpointed as `evidence/original_return.zip`.
- Old `04_normalized_mineru/<chunk>/original_return` folders and matching `03_return_inbox/client` folders can be safely cleaned after adoption/checkpointing.
- Stale derived CSV reports can be audited and archived.

## New / changed commands

### Adopt evidence layout

```powershell
python book_pipeline.py adopt-evidence-layout --project "<PROJECT>"
python book_pipeline.py adopt-evidence-layout --project "<PROJECT>" --apply
```

By default, folder-style sources without an existing ZIP are checkpointed into:

```text
04_normalized_mineru/<chunk>/evidence/original_return.zip
```

Disable that only when needed:

```powershell
python book_pipeline.py adopt-evidence-layout --project "<PROJECT>" --apply --no-create-source-zip
```

### Cleanup evidence duplicates

Dry run first:

```powershell
python book_pipeline.py cleanup-evidence-duplicates --project "<PROJECT>" --include-old-original-return --include-client-return-source
```

Apply only after reviewing the report:

```powershell
python book_pipeline.py cleanup-evidence-duplicates --project "<PROJECT>" --include-old-original-return --include-client-return-source --apply
```

Optional API extracted-source cleanup remains separate:

```powershell
python book_pipeline.py cleanup-evidence-duplicates --project "<PROJECT>" --include-extracted
```

### Derived report freshness

Old client/image CSV reports are snapshots. After migration or source-folder cleanup, they can contain stale paths and old image-selection conventions.

Audit:

```powershell
python book_pipeline.py audit-derived-reports --project "<PROJECT>"
```

Dry-run archive:

```powershell
python book_pipeline.py archive-stale-reports --project "<PROJECT>"
```

Apply archive:

```powershell
python book_pipeline.py archive-stale-reports --project "<PROJECT>" --apply
```

Archived reports are moved under:

```text
07_reports/_archived_derived_reports/<timestamp>/
```

## Recommended sequence for old client projects

```powershell
python book_pipeline.py audit-derived-reports --project "<PROJECT>"
python book_pipeline.py adopt-evidence-layout --project "<PROJECT>"
python book_pipeline.py adopt-evidence-layout --project "<PROJECT>" --apply
python book_pipeline.py audit-evidence-storage --project "<PROJECT>"
python book_pipeline.py cleanup-evidence-duplicates --project "<PROJECT>" --include-old-original-return --include-client-return-source
python book_pipeline.py cleanup-evidence-duplicates --project "<PROJECT>" --include-old-original-return --include-client-return-source --apply
python book_pipeline.py index-mineru-evidence --project "<PROJECT>"
python book_pipeline.py archive-stale-reports --project "<PROJECT>"
python book_pipeline.py archive-stale-reports --project "<PROJECT>" --apply
```

## Safety model

Do not delete source folders until:

1. active evidence files are copied,
2. JSON-referenced images are preserved,
3. `evidence/evidence_manifest.json` exists, and
4. `evidence/original_return.zip` exists.

The cleanup command only targets old source folders when the audit marks them safe.

