# Book Pipeline 3.4.8.9-architecture.3 — Section 3 models and nomenclature contracts

This is a no-feature architecture patch. It extracts Section 3 identity,
lifecycle, lane, naming, and report-schema contracts without moving conversion
commands or changing runtime behavior.

## Stem

The old Section 3 structure is inherited as a compatibility surface, but it is
also something we are deliberately improving. Section 3 became the stress-test
section because API conversion, planned manual conversion, return validation,
page coverage, normalization, and recovery classes all collided there.

This patch addresses the deeper identity pressure:

```text
weak filenames / weak identity
→ giant CSV mediation
→ hard-to-debug wrong folders and wrong projects
```

## Branch

New contract files:

```text
book_pipeline_core/sections/section3_conversion_exchange/
  models.py
  naming.py
  lifecycle.py
  lanes.py
  report_schemas.py
  CONTRACT.md
```

Updated compatibility surface:

```text
book_pipeline.py
```

`book_pipeline.py` now imports Section 3 report schema constants from the
section-local `report_schemas.py`. Public constant names remain available for
legacy callers.

New tests:

```text
tests/test_section3_conversion_exchange_models.py
```

New architecture note:

```text
docs/architecture/architecture_3_section3_models_nomenclature_plan.md
```

## Nomenclature policy

CSV is not identity authority. CSV may report identity, but should not invent
identity or carry giant path lists as a replacement for clear file identity.

Architecture direction:

```text
identity carried by naming contracts + expected storage role
CSV used only as compact report or regenerable cache
no giant absolute-path CSVs as primary mediation
```

Future project-scoped examples:

```text
01_plan_qedcalc
qedcalc__nomenclature.md
qedcalc__conversion_manifest.json
```

Project-scoped filenames use `__` between project id and descriptor so project
ids may contain single underscores without ambiguous parsing.

Future canonical conversion stem:

```text
{project_id}__{object_kind}__{ordinal}__p{start:04d}-p{end:04d}__{lane}__{revision}
```

Examples:

```text
qedcalc__chunk__003__p0081-p0120__api__r01.pdf
qedcalc__return__003__p0081-p0120__api__r01.zip
qedcalc__evidence__003__p0081-p0120__api__r01/
```

Legacy aliases remain accepted:

```text
003__mineru_p0081-p0120__moderate.pdf
```

## Lane model

Lane A — API-managed conversion:

```text
system tracks submit/upload/poll/fetch/validate/normalize middle states
```

Lane B — planned manual conversion:

```text
human tracks conversion middle states
system tracks expected slot + deposited return + validation
```

Lane C — external/ad-hoc adoption:

```text
postponed until Section 2/5 implications stabilize
```

## Return

This patch gives future Section 3 extraction a stable target:

```text
identity models
naming parser/formatter
wrong-project detection
lifecycle vocabulary
lane vocabulary
section-local report schemas
```

It intentionally does not implement:

```text
mass file rename
API state-machine driver
legacy upload adoption
external adoption
Section 3 UI changes
command movement
```

## Validation

Validated with:

```text
python -c "import book_pipeline"
python -c "import book_pipeline_core"
python -m py_compile book_pipeline.py book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

57 tests passed in the patch worktree.
