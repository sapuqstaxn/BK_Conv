---
assistant_shelf:
  shelf_kind: investigation_handle
  file_kind: markdown
  status: active
  lifecycle: investigation_open
  update_frequency: open_handle
  stage: "3.4"
  version: "3.4.8.9-architecture.10"
  default_selected: true
  review_status: current
  physical_path: docs/investigations/3.4/section3_return_nomenclature_proposal.md
  logical_path: app_context/docs/investigations/3.4/section3_return_nomenclature_proposal.md
---

# Section 3 Return Nomenclature Proposal

## Stem

Downloaded API returns and normalized evidence should eventually default to the
canonical Section 3 nomenclature. Architecture.10 records this as a proposal and
gate, not as a rename/migration.

## Branch

Canonical object family:

```text
chunk:
  {project_id}__chunk__{ordinal}__p{start:04d}-p{end:04d}__{lane}__{revision}.pdf

return:
  {project_id}__return__{ordinal}__p{start:04d}-p{end:04d}__{lane}__{revision}.zip

evidence:
  {project_id}__evidence__{ordinal}__p{start:04d}-p{end:04d}__{lane}__{revision}/
```

Example:

```text
qedcalc__chunk__003__p0081-p0120__api__r01.pdf
qedcalc__return__003__p0081-p0120__api__r01.zip
qedcalc__evidence__003__p0081-p0120__api__r01/
```

Tentative image/evidence item family:

```text
{project_id}__image__{ordinal}__p{start:04d}-p{end:04d}__{lane}__{revision}__img{image_index:04d}.png
```

This image form is only a proposal because MinerU return packages may already
carry internal image references that Section 4 consumes. Handle: S3-LH-035.

Compatibility rule:

```text
Legacy chunk names remain accepted aliases.
Canonical targets may be derived and reported.
Actual rename/migration requires a future dry-run report and explicit apply step.
```

## Return

Architecture.10's code can derive target names and classify observed names, but
it does not rename or move files. Future architecture work should first add a
preview report:

```text
observed_name
nomenclature_state
expected_canonical_stem
legacy_alias
affected_section4_5_paths
proposed_action
```
