# Book Pipeline 3.4.8.9-architecture.2 — shared helper extraction patch

## Stem

This is a no-feature architecture patch.

The pressure is not a single bug. The old `book_pipeline.py` file is too heavy:
small local edits require global re-orientation, and Section 3 development made
that contradiction visible. Architecture.2 starts reducing that load by moving
only dependency-light shared helpers into `book_pipeline_core/shared/`.

## Branch

Moved helper implementations into:

```text
book_pipeline_core/shared/text_io.py
book_pipeline_core/shared/csv_io.py
book_pipeline_core/shared/json_io.py
book_pipeline_core/shared/time_utils.py
book_pipeline_core/shared/naming.py
book_pipeline_core/shared/path_utils.py
```

`book_pipeline.py` keeps compatibility wrappers, so existing commands/tests can
still call:

```python
bp.read_csv(...)
bp.write_csv(...)
bp.read_json_safely(...)
bp.sanitize_name(...)
bp.rel_to_project(...)
```

Future section modules should import from the shared modules directly.

No behavior was moved for:

```text
CLI parser
command_* functions
Section 3 upload/token/recovery logic
schemas
Streamlit UI
manager logic
legacy upload adoption
```

## Return

This patch proves a low-risk extraction pattern:

```text
core implementation in book_pipeline_core/shared/
legacy compatibility wrapper in book_pipeline.py
equivalence tests in tests/
manager install root remains book_pipeline_core/**
```

## Architecture.3 notes

During this extraction, the page range handle parser was deliberately *not* moved
from Section 3-adjacent code into shared helpers. It is important but identity
sensitive. Architecture.3 should treat it as part of Section 3 conversion identity
modeling, then decide which parser surface becomes shared.

## Validation

Expected validation:

```powershell
python -c "import book_pipeline"
python -c "import book_pipeline_core"
python -m py_compile book_pipeline.py book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```
