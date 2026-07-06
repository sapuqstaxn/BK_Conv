# Book Pipeline 3.4.8.9-architecture.1 — No-feature architecture skeleton patch

This patch is intentionally structure-only.

It does not move Section 3 behavior yet. It first proves that the manager can
install package directories and that the app can import after a modular package
appears.

## Why this patch exists

The previous modularization attempt exposed two issues:

1. The manager install contract skipped a new module file.
2. The monolithic `book_pipeline.py` makes small local edits require too much
   full-app re-orientation.

The first issue caused `ModuleNotFoundError` when `book_pipeline.py` imported
`section3_api_orchestration.py` but the manager did not install that file.

The second issue is the deeper architecture problem: future patches need
section-local mental offload.

## Files added

```text
section3_api_orchestration.py
book_pipeline_core/
tests/test_architecture_import_contract.py
docs/architecture/
```

`section3_api_orchestration.py` is included to repair the current partial
install state from the previous pre-3.4.8.9 patch. The package skeleton is the
new stable destination for future extraction.

## Package skeleton

```text
book_pipeline_core/
  shared/
  cli/
  ui/
  sections/
    section1_intake/
    section2_structure/
    section3_conversion_exchange/
    section4_review/
    section5_assembly/
    section6_storage/
```

## Contract

`VERSION.json` declares `install_roots: ["book_pipeline_core"]`.

This patch requires manager `0.3.2` or later.

## Validation

Expected manager smoke tests:

```powershell
python -m py_compile book_pipeline.py
python -m py_compile book_pipeline_milestone3_4_pipeline_app.py
python -c "import book_pipeline"
python -m unittest discover -s tests -v
```

## Next patch after this

```text
3.4.8.9-architecture.2
  extract shared boring helpers only
  keep compatibility wrappers
  no Section 3 feature rewrite yet
```
