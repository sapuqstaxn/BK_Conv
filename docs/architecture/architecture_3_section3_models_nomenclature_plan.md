# Architecture 3 — Section 3 models, state diagram, and nomenclature contracts

## Stem

Architecture.3 inherits the old file-based Book Pipeline but does not treat the
old Section 3 structure as clean. The old script created too much CSV mediation
because filenames and identities were weak.

Core contradiction:

```text
small local conversion change wanted
vs
global identity/path/report re-orientation required
```

Mediation:

```text
extract explicit models and nomenclature contracts first
do not move behavior yet
do not mass-rename files yet
```

## Branch

This patch adds:

```text
book_pipeline_core/sections/section3_conversion_exchange/
  models.py
  naming.py
  lifecycle.py
  lanes.py
  report_schemas.py
  CONTRACT.md
```

No API submit/poll/fetch, return-status, normalization, legacy adoption, or UI
behavior is moved.

## Nomenclature policy

CSV is not identity authority. CSV may report identity, but must not become the
source of truth for file identity.

Default architecture direction:

```text
identity carried by naming contracts + expected storage role
CSV used only as compact report or regenerable cache
no giant absolute-path CSVs as primary mediation
```

Future project-scoped names:

```text
01_plan_qedcalc
qedcalc__nomenclature.md
qedcalc__conversion_manifest.json
```

Double underscore is used in project-scoped filenames to avoid ambiguity when a
project id itself contains underscores.

Future canonical conversion stems:

```text
{project_id}__{object_kind}__{ordinal}__p{start:04d}-p{end:04d}__{lane}__{revision}
```

Example:

```text
qedcalc__chunk__003__p0081-p0120__api__r01.pdf
qedcalc__return__003__p0081-p0120__api__r01.zip
qedcalc__evidence__003__p0081-p0120__api__r01/
```

Legacy names remain accepted aliases:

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

Lane C — external adoption:

```text
postponed until Section 2/5 implications stabilize
```

## State diagram vocabulary

Architecture.3 defines vocabulary only:

- TaskState
- ArtifactState
- CoverageState
- NormalizationState
- RecoveryClass
- ManualAcquisitionState

The API one-button path remains incomplete until future patches turn this
vocabulary into a driver/state-machine.

## Return

What this patch gains:

```text
Section 3 identity vocabulary is importable
naming contracts can detect wrong-project placement
legacy chunk names remain parsable
report schemas are section-local constants
future architecture.4 can extract pure Section 3 helpers with less risk
```

Do not proceed to behavior extraction until these contracts pass manager install
and import smoke tests.
