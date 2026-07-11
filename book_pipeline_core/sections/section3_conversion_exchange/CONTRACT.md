# Section 3 Conversion Exchange Contract

Section 3 owns the concrete conversion exchange lifecycle.

This contract inherits the old file-based app, but does not treat the old
naming/report structure as clean. Old names remain accepted aliases while the
new architecture defines explicit identity, nomenclature, lane, and lifecycle
contracts.

## Core principle

```text
Old architecture = compatibility surface.
New architecture = explicit contracts.
```

## Section 3 owns

- conversion object identity
- page-range handles such as `p0001-p0040`
- physical upload partitions
- `02_upload_queue/` compatibility storage
- MinerU API token/request planning
- API submit/poll/fetch/refetch/retry coordination
- planned manual return slots
- return identity and artifact validation
- page coverage
- normalization/evidence adoption into active packages

## Section 3 does not own

- Section 2 book semantics, except as advisory boundaries
- Section 5 assembly order
- Section 6 global storage cleanup policy
- App Update Manager installation rules

## Nomenclature policy

CSV is not identity authority.

CSV may report identity, but should not invent identity or carry giant path
lists as a substitute for clear naming. Default Section 3 reports should prefer
compact identity fields and grouped path roles over repeated absolute paths.

Canonical names should carry enough information to detect files placed in the
wrong folder or wrong project.

### Project-scoped names

Future project-scoped directories and files may use forms such as:

```text
01_plan_qedcalc
qedcalc__nomenclature.md
qedcalc__conversion_manifest.json
```

Project-scoped filenames use double underscore between project id and descriptor
so project ids may contain single underscores without ambiguous parsing. Loose
legacy forms such as `qedcalc_nomenclature.md` are accepted only as ambiguous
aliases.

Existing folder names such as `01_plan/` and `07_reports/` remain supported.
Architecture.3 only defines parsers/formatters; it does not rename folders.

### Conversion object stems

Canonical conversion object stems use:

```text
{project_id}__{object_kind}__{ordinal}__p{start:04d}-p{end:04d}__{lane}__{revision}
```

Examples:

```text
qedcalc__chunk__003__p0081-p0120__api__r01.pdf
qedcalc__return__003__p0081-p0120__api__r01.zip
qedcalc__evidence__003__p0081-p0120__api__r01/
```

Legacy names remain aliases:

```text
003__mineru_p0081-p0120__moderate.pdf
```

## Identity fields

```text
page_range_handle:
  global-looking locator pattern, e.g. p0001-p0040

chunk_id:
  durable project-local conversion identity

source_page_start / source_page_end:
  authoritative numeric coordinates

project_id:
  guard against wrong-project placement

revision:
  future partition/retry/downscale revision such as r01/r02
```

The page range handle is not the full identity. The same page range may exist
for different source PDFs, lanes, qualities, revisions, or projects.

## Lanes

### Lane A: API-managed conversion

The system tracks the middle-state diagram:

```text
submit -> upload -> poll -> fetch -> validate -> normalize -> evidence ready
```

### Lane B: planned manual conversion

A human tracks most of the conversion middle states outside the app. The system
tracks:

```text
expected slot -> deposited return -> validation -> normalization
```

### Lane C: external/ad-hoc adoption

Postponed until Section 2/5 implications stabilize. Architecture.3 reserves the
lane name only.

## Lifecycle vocabulary

Architecture.3 defines state vocabulary only. Behavior remains in the legacy
compatibility surface until later architecture steps.

- `TaskState`
- `ArtifactState`
- `CoverageState`
- `NormalizationState`
- `RecoveryClass`
- `ManualAcquisitionState`

## Architecture.3 boundary

Architecture.3 may add:

- models.py
- naming.py
- lifecycle.py
- lanes.py
- report_schemas.py
- tests and docs

Architecture.3 must not move:

- API submit/poll/fetch commands
- manual return ingestion behavior
- legacy upload adoption behavior
- Streamlit Section 3 UI behavior
- Section 5 assembly behavior


## Architecture.4 legacy handle discipline

Legacy assumptions are tracked in:

```text
docs/investigations/3.4/section3_legacy_assumption_handles.md
docs/investigations/3.4/section3_legacy_assumption_handles.json
```

Code comments should only point to the handle id, e.g.

```python
# Legacy handle: S3-LH-002.
```

Do not duplicate long explanations inside code.

## Architecture.4 no-CSV-mediation extension

Section 3 should not create giant CSVs just to remember what file names mean.
Default reports should be compact and regenerable. Identity should be carried by
project-scoped/canonical names, page-range handles, lane/revision fields, and
explicit manifests when necessary.


## Architecture.5 compact report helper boundary

Architecture.5 adds pure report-policy and row-builder helpers:

```text
report_policy.py
report_rows.py
```

These helpers may:

- truncate long previews deterministically
- group status counts
- reject absolute paths as default report identity
- build compact row dictionaries
- point to legacy assumption handles

These helpers must not:

- scan the filesystem
- submit/poll/fetch API jobs
- normalize returns
- rename files
- replace Section 3 command behavior
- create giant CSV mediation as identity authority

Legacy handle: `S3-LH-007`.


## Architecture.6 explicit state-classifier boundary

Architecture.6 adds pure state classifiers:

```text
coverage_state.py
recovery_policy.py
```

These helpers separate state axes that old reports often collapsed into one
field:

```text
task/API state
artifact/download state
page coverage state
normalization/evidence state
recovery decision
```

The old report fields remain compatibility outputs. New code should prefer a
state tuple plus `RecoveryDecision` internally, then map back to old columns when
needed.

Legacy handles:

```text
S3-LH-008 current_return_status as mixed state bucket
S3-LH-009 retry_reason_code as overloaded control signal
S3-LH-010 manual/client/web returns bypass API state diagram
```

Architecture.6 must not move API submit/poll/fetch, normalization, Streamlit UI,
or legacy adoption behavior.


## Architecture.7 classifier-integration boundary

Architecture.7 adds legacy row adapters:

```text
legacy_row_adapters.py
```

These adapters may:

- translate old report-row dictionaries into explicit state axes
- map internal enum states back to legacy CSV labels
- produce non-behavioral investigation gap codes for unfinished API middle states
- keep command behavior gates stable while classifier integration begins

These adapters must not:

- submit, poll, fetch, refetch, or retry API work
- define timeout policy for active/pending API states
- decide token-spending command behavior without explicit future policy
- rename files or change report schemas

Legacy handles:

```text
S3-LH-011 inline report-builder classification logic
S3-LH-012 external CSV labels differ from internal enum names
S3-LH-013 refetch/retry predicates are behavior gates
S3-LH-014 active/pending API states lack timeout policy
S3-LH-015 missing return lacks reupload-then-download orchestration plan
```

The old API lane download logic is evidence, not authority. Architecture.7 records
unsupported middle states as handles instead of silently inventing one-button
behavior.

## Architecture.8 API workflow-operation boundary

Architecture.8 adds pure operation and selection contracts:

```text
api_workflow_operations.py
chunk_selection.py
legacy_api_operation_adapters.py
```

These helpers may:

- name stable API/manual workflow operations
- describe whether an operation mutates local files, remote API state, or token quota
- map stable operations to old individual-button/CLI surfaces
- parse explicit project-local chunk selectors such as `1,3,5-7`
- accept canonical and legacy chunk identifiers as selector handles
- define manageable future one-button workflow presets as non-executing contracts

These helpers must not:

- decide which recovery operation should run from current state
- auto-terminate pending jobs
- reupload or refetch files
- spend token quota
- alter existing command behavior
- change report schemas
- introduce state-derived selectors such as `all_failed` before state-machine policy exists

Legacy handles:

```text
S3-LH-021 stable API operations vs unstable state judgement
S3-LH-022 chunk selection is project-scoped
S3-LH-023 legacy individual buttons are compatibility operation surfaces
S3-LH-024 state-derived bulk selectors are not stable yet
S3-LH-025 one-button API should mean a named workflow option, not every case at once
```

Architecture.8 preserves old buttons/commands as compatibility surfaces. Future UI
work may hide them inside an advanced panel only after named workflow options and
state recommendations are explicit.



## Architecture.9 API upload-workflow planning boundary

Architecture.9 adds pure upload-workflow planning contracts:

```text
api_upload_workflow.py
api_upload_workflow_policy.py
```

These helpers may:

- name the stable upload workflow loops
- describe token allocation as capacity planning, not recovery judgement
- describe request-batch grouping by page/file limits
- define lane-collaboration contracts for API, planned-manual, and external lanes
- classify batch-continuation gates as unresolved policy when an earlier batch failed
- summarize an upload workflow plan without writing files or calling the network
- keep handle provenance visible in docs and code pointers

These helpers must not:

- submit, poll, fetch, refetch, retry, reupload, or normalize
- decide timeout policy
- continue after failed/pending batches automatically
- spend token quota
- replace old CLI/button behavior
- change existing report schemas
- make manual lane depend on API token state

Legacy handles:

```text
S3-LH-026 API batch-failure termination policy is undefined
S3-LH-027 token accommodation is upload planning, not recovery judgement
S3-LH-028 manual upload can reuse partition/batch plan without API token state
S3-LH-029 one-button API means named workflow preset, not universal recovery
S3-LH-030 handle provenance should live in durable handle files, not memory
S3-LH-031 workflow foundation should stay above token-allocation details
```

Architecture.9 intentionally keeps the "big loop / small loop / execution pass"
visible as contract rows. It does not promote incomplete legacy execution behavior
into a state-machine authority.


## Architecture.10 recovery-routing boundary

Architecture.10 adds pure API recovery workflow routing and return nomenclature
gates.

It may classify:

```text
task/artifact/coverage/normalization state
→ workflow option
→ operation handles
→ automation gate
→ return nomenclature gate
```

It must not execute:

```text
submit
poll
fetch
refetch
retry
reupload
normalize
rename
migrate
delete
```

The state-machine layer is not the workflow. It only recommends among fixed
workflow/operation handles from architecture.8 and architecture.9.

### Return nomenclature gate

Default future target names are:

```text
{project_id}__return__{ordinal}__p{start:04d}-p{end:04d}__{lane}__{revision}.zip
{project_id}__evidence__{ordinal}__p{start:04d}-p{end:04d}__{lane}__{revision}/
```

Architecture.10 may derive those targets and report ambiguity. It does not
rename old downloads or normalized evidence folders. Legacy aliases remain
accepted until a future dry-run nomenclature migration report and explicit apply
step exist.

### New handles

```text
S3-LH-032 downloaded API return naming is not yet canonicalized
S3-LH-033 normalized evidence folder naming may inherit legacy chunk names
S3-LH-034 retry/repartition returns need revision identity
S3-LH-035 return item image IDs may not be project/chunk scoped
S3-LH-036 canonical target derivation should be observable before rename
```


## Architecture.11 recovery-preview boundary

Architecture.11 adds dry-run API recovery workflow preview helpers:

```text
api_recovery_preview_profiles.py
api_recovery_preview.py
```

The preview layer may:

- read existing Section 3 coverage/page/task rows
- call architecture.10 recommendation helpers
- write advisory preview and summary reports
- expose switchable preview profiles
- hide or show operation handles depending on a profile
- keep profile/handle provenance visible for future re-entry

The preview layer must not:

- execute recommended operations
- emit a command queue
- retry, refetch, reupload, poll, submit, fetch, or normalize
- rename downloads or evidence folders
- enforce timeout policy
- spend tokens
- become the source-of-truth state-machine policy

Default profile rule:

```text
prototype_safe = advisory dry-run rows only
observe_only = state/gate observation without actionable operations
routing_experiment = provisional matrix exposure for tests only
```

Legacy handles:

```text
S3-LH-037 dry-run recovery preview is advisory, not a command queue
S3-LH-038 state-decision presentation must remain switchable and patchable
S3-LH-039 recovery workflow routing profiles are prototype surfaces
```

## Architecture.12 movement mediation

Architecture.12 adds a report-only lane mediation map. It records repeatable
movement under old/new practice overlap by separating:

```text
practice_label:
  the changeable human description of the work

stable_mediating_form:
  the more durable form that carries the movement under obstruction

repeatable_code_surface:
  the module/function/schema/operation handle that can reproduce the movement
```

This prevents checklist words from becoming fake automation. API upload and
recovery movement must remain traceable through forms such as page-range
partitions, token budget records, request batch plans, operation handle
sequences, API task-state reports, return nomenclature gates, normalization
contracts, coverage proof reports, evidence package contracts, and report
registry contracts.

Architecture.12 does not execute, retry, reupload, refetch, normalize, move
evidence, clean duplicates, delete reports, enforce timeout policy, or spend
tokens.

## Architecture.13 API lane practice boundary

Architecture.13 adds a report-only API lane practice surface:

```text
api_lane_practice.py
section3-api-lane-practice
```

It converts Architecture.11 recovery preview rows into Architecture.13 practice
rows by binding actual preview state to Architecture.12 mediating forms.

The practice surface has two modes:

```text
rehearsal:
  known route, fixed operation handles, stable gates, report-only repetition

debugging:
  unclear, blocked, contradictory, manual, or situated investigation that must
  not be forced into fixed automation too early
```

The practice layer may:

- read existing recovery preview rows
- optionally refresh the dry-run preview
- map operations to API-lane movement ids
- report mediating forms present and missing
- emit success/failure pattern codes
- emit debug questions for manual investigation
- write practice, summary, and debug-question reports

The practice layer must not:

- execute preview rows as commands
- submit, poll, fetch, refetch, retry, reupload, or normalize
- move or delete evidence
- adopt orphan returns
- clean duplicates
- update/delete reports destructively
- enforce timeout policy
- spend tokens

All Architecture.13 practice rows must keep:

```text
mutation_allowed = no
token_spend_allowed = no
```

Legacy handles:

```text
S3-LH-042 movement rehearsal binds actual project state to repeatable mediating forms before apply exists
S3-LH-043 debugging mode protects situated investigation from premature route fixation
S3-LH-044 debug rows may graduate into rehearsal but must not be forced into fixed automation
S3-LH-045 successful smoke test is not installation proof unless package staged real file changes
```



## Architecture.14 return stewardship and patch corridor boundary

Architecture.14 adds a report-only return stewardship surface:

```text
return_stewardship.py
section3-return-stewardship
```

It reads existing registered Section 3 reports and classifies the post-upload
state before any temporary user-assistant patch can be staged.  The intent is to
keep emergency fixes visible and reversible instead of silently editing generated
reports or chunk status.

Architecture.14 separates two cases that should not share the same danger level:

```text
registered missing/failed/not-there returns:
  already belong to the upload queue and inherit system nomenclature

external orphan/adoption candidates:
  outside the register, requiring future identity, naming, report registration,
  and evidence adoption design
```

The stewardship layer may:

- read upload coverage, return object, reupload queue, return group, exception,
  and API lane practice reports
- classify return coverage, normalization, evidence, and old-report boundaries
- emit candidate-only patch corridor rows
- emit manual return deposit candidate rows for registered chunks
- defer outside-register orphan/adoption rows
- summarize stewardship surfaces and danger levels

The stewardship layer must not:

- change chunk status
- apply overrides
- manually deposit returns
- move or delete evidence
- clean duplicates
- adopt orphans
- edit generated reports in place
- submit, poll, fetch, refetch, retry, reupload, or normalize
- enforce timeout policy
- spend tokens

All Architecture.14 patch-corridor rows must keep:

```text
patch_corridor_state in {observed, candidate}
mutation_allowed = no
token_spend_allowed = no
apply_allowed = no
```

Legacy handles:

```text
S3-LH-046 temporary user-assistant patches require a recorded corridor before mutation
S3-LH-047 status overrides and manual return deposits are different patch types
S3-LH-048 registered missing returns are not external orphans
S3-LH-049 old reports remain historical; overrides live in a separate ledger
S3-LH-050 external orphan/adoption is deferred until naming and report registration exist
```

## Architecture.15 return coverage and normalization practice boundary

Architecture.15 adds a report-only return coverage and normalization practice
surface:

```text
return_coverage_normalization_practice.py
section3-return-coverage-normalization-practice
```

It reads Architecture.14 stewardship/candidate rows plus existing coverage,
return-object, page-coverage, and artifact-audit reports. It keeps three
different questions visible:

```text
Is a registered/material return visible?
Is page coverage proven?
Is the return ready for normalization rehearsal?
```

A manual return deposit candidate is only a possible future evidence source. It
must not be treated as deposited evidence.

The practice layer may:

- classify coverage proof without collapsing material and page coverage
- rehearse normalization input/output contracts
- link registered chunks to manual-deposit and patch-corridor candidates
- record success/failure patterns
- emit situated debugging questions for contradictory or unclear proof
- summarize rehearsal/debugging states

The practice layer must not:

- stage or apply patch candidates
- deposit, copy, extract, rename, or normalize returns
- edit historical reports in place
- move or delete evidence
- clean duplicates
- adopt external orphans
- submit, poll, fetch, refetch, retry, or reupload
- enforce timeout policy
- spend tokens

All Architecture.15 rows must keep:

```text
staging_allowed = no
mutation_allowed = no
token_spend_allowed = no
apply_allowed = no
```

Legacy handles:

```text
S3-LH-051 registered return coverage and page coverage are separate proof axes
S3-LH-052 manual deposit candidates are not deposited evidence
S3-LH-053 normalization rehearsal names input/output contracts without execution
S3-LH-054 contradictory proof enters debugging instead of fixed rehearsal
S3-LH-055 repeated practice patterns feed logic fixes rather than silent report edits
```

## Architecture.16 evidence and historical-report risk boundary

Architecture.16 adds a report-only evidence and report-lineage classifier:

```text
evidence_report_risk_register.py
section3-evidence-report-risk-register
```

It keeps these proof axes separate:

```text
content duplication
evidentiary-role duplication
historical retention value
report lineage
report regenerability
information-equivalence proof
cleanup danger
```

The risk-register layer may:

- passively inventory registered normalized/API/manual evidence surfaces
- record bounded content fingerprints where safe
- classify active, supporting, historical, duplicate-candidate, conflicting,
  unregistered, missing-expected, and unknown-role evidence
- record report producer/input/downstream lineage
- identify stale, incomplete, conflicting, historical, superseded, and
  unknown-producer report states
- emit immutable report-conflict review rows
- emit review-only cleanup-risk candidates
- feed repeated evidence/report contradictions back toward rehearsal/debugging
  and tested logic fixes

The risk-register layer must not:

- delete, move, rename, archive, or rewrite evidence
- edit or replace historical reports in place
- stage or apply patch candidates
- deposit manual returns
- perform duplicate cleanup
- adopt external orphans
- execute API operations
- spend tokens

All Architecture.16 cleanup-risk rows must keep:

```text
cleanup_allowed = no
mutation_allowed = no
apply_allowed = no
```

Legacy handles:

```text
S3-LH-056 age alone cannot determine evidence/report disposability
S3-LH-057 content duplication and evidentiary duplication are separate
S3-LH-058 safe regenerability requires producer, inputs, and equivalence proof
S3-LH-059 historical reports remain immutable; corrections use lineage/patch records
S3-LH-060 repeated evidence/report debugging patterns become tested logic fixes
```



## Architecture.17 append-only patch staging boundary

Architecture.17 adds the first durable patch-corridor write surface:

```text
patch_staging.py
section3-patch-staging-ledger
section3-patch-stage
section3-patch-abandon
```

The durable ledger is:

```text
01_plan/section3_patch_stage_events.csv
```

Its events are append-only. Staging and abandonment may append events, but must
not delete or edit prior event rows.

Architecture.17 may:

- stage current `status_override_candidate` rows with observed, proposed, and
  rollback values
- stage current `manual_return_deposit_candidate` rows with a source reference
  and bounded fingerprint/metadata observation
- validate current candidate and source snapshots against staged snapshots
- append abandonment while retaining the original stage
- emit staging, validation, re-entry-preview, and summary reports
- name future narrow apply/rollback families as not implemented

Architecture.17 must not:

- apply a status override
- copy, move, extract, rename, register, or normalize a manual return
- edit generated or historical reports in place
- stage cleanup, report replacement, or outside-register orphan adoption
- execute API operations
- spend tokens

Every Architecture.17 stage/report row must keep:

```text
project_state_mutation_allowed = no
token_spend_allowed = no
apply_allowed = no
```

The only allowed mutation is an explicitly confirmed append to the plan ledger.

Legacy handles:

```text
S3-LH-061 staged intention is not applied project-state change
S3-LH-062 abandonment appends history instead of deleting the staged record
S3-LH-063 status overrides and manual deposits remain separate apply/rollback families
S3-LH-064 candidate/source drift blocks future apply review
S3-LH-065 repeated staged patterns feed rehearsal and tested logic fixes
```


## Architecture.18 boundary

Architecture.18 adds a registered stewardship-transition preview. It consumes
Architecture.14–17 reports and represents cleanup/adoption-side movement as
non-mutating proposals.

Architecture.18 fixes:

- deterministic subject/movement proposal identity
- separate visibility, authority, evidence, workflow-reentry, location, and
  material effect surfaces
- supporting-ground and blocking codes
- preservation obligations
- current proposal-basis fingerprints
- explicit user/future-assistant judgment questions
- debugging routes for unknown or contradictory relations
- `observed`, `review_required`, `blocked`, and `stale` preview vocabulary

Architecture.18 keeps these distinctions:

```text
content match != subject identity
registered correspondence != evidence recognition
evidence recognition != coverage
coverage != normalization
normalization != workflow re-entry
authority retirement != material removal
```

Architecture.18 must not:

- stage or apply stewardship transitions
- change status or authority
- deposit, copy, move, rename, normalize, archive, or delete material
- rewrite historical reports
- register/adopt outside-register orphans
- execute API operations or spend tokens

All Architecture.18 rows keep:

```text
stage_family_supported = no
mutation_allowed = no
token_spend_allowed = no
apply_allowed = no
```

The preview records a current basis fingerprint. Authoritative future drift
validation belongs to a later staging contract.
