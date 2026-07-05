# Book Pipeline 3.4.8.3 — Section 3 Storage Contract Patch

## Purpose

This patch turns Section 3 evidence/migration reporting into a grouped, retrieval-oriented system.

The rule is:

```text
Record state, decisions, exceptions, and verification.
Do not record deducible workflow mechanics.
```

Default reports no longer write one row per copied image/file. They group by shared path roots, shared operation, shared source/destination pattern, shared status, and shared source kind. Full per-file logs are available only with `--verbose-file-log`, written as compressed JSONL under `07_reports/debug/`.

## New grouped reports

`adopt-evidence-layout` now writes:

```text
07_reports/section3_path_groups.csv
07_reports/section3_operation_groups.csv
07_reports/section3_chunk_group_summary.csv
07_reports/section3_migration_plan.csv
07_reports/section3_exceptions.csv
```

It also writes a compact legacy alias:

```text
07_reports/evidence_layout_migration_plan.csv
```

That alias is grouped too. It is not the old per-file template.

`audit-evidence-storage` now writes:

```text
07_reports/section3_storage_summary.csv
```

and a grouped alias:

```text
07_reports/evidence_storage_audit.csv
```

`cleanup-evidence-duplicates` now writes:

```text
07_reports/section3_cleanup_plan.csv
```

and a grouped alias:

```text
07_reports/evidence_duplicate_cleanup_report.csv
```

## Path grouping contract

Path roots are recorded once in:

```text
section3_path_groups.csv
```

Operation and chunk summaries then use path group IDs and suffixes.

Example:

```text
SRC_CLIENT = 03_return_inbox/client
ACTIVE_NORMALIZED = 04_normalized_mineru
```

Chunk rows should show only the differentiating suffix, not the repeated base path.

## Maximum absorption rule

When multiple grouping labels are possible, Section 3 chooses broad, known roots that absorb the maximum number of rows while still being meaningful. For example, many source paths under client returns are grouped under `SRC_CLIENT`, not one path group per return folder or image.

## Verification

Grouped reports preserve consistency checks through:

```text
file_count
total_bytes
content_multiset_hash
```

`content_multiset_hash` ignores file names and paths. It hashes the multiset of file contents/sizes, so renaming or moving files does not change the verification identity.

## Optional verbose logs

Use only for debugging:

```powershell
python book_pipeline.py adopt-evidence-layout --project "<PROJECT>" --verbose-file-log
python book_pipeline.py audit-evidence-storage --project "<PROJECT>" --verbose-file-log
python book_pipeline.py cleanup-evidence-duplicates --project "<PROJECT>" --verbose-file-log
```

Verbose logs are compressed:

```text
07_reports/debug/section3_file_operations.jsonl.gz
07_reports/debug/section3_storage_audit_file_items.jsonl.gz
07_reports/debug/section3_cleanup_file_operations.jsonl.gz
```

## Streamlit

The MinerU Returns / Evidence section now exposes the verbose-log checkbox and displays the grouped Section 3 reports before legacy aliases.

## Validation

The patch was validated with:

```powershell
python -m py_compile book_pipeline.py
python -m py_compile book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

Test result: 27 tests passed.
