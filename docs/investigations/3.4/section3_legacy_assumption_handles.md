---
assistant_shelf:
  shelf_kind: investigation_handle
  file_kind: markdown
  status: active
  lifecycle: investigation_open
  update_frequency: open_handle
  stage: "3.4"
  version: "3.4.8.9-architecture.15"
  default_selected: true
  review_status: current
  physical_path: docs/investigations/3.4/section3_legacy_assumption_handles.md
  logical_path: app_context/docs/investigations/3.4/section3_legacy_assumption_handles.md
---

# Section 3 Legacy Assumption Handles

## Stem

These handles record old assumptions we inherit but do not endorse. They should
prevent silent legacy behavior from becoming invisible during extraction.

## Branch

### S3-LH-001 — `upload_manifest.csv` as old authority

Current status: compatibility surface only.  
Risk: still used by coverage and identity fallback.  
Future action: replace with Section 3 partition plan authority after naming and
models are stable.

### S3-LH-002 — client folder suffix `.pdf-<task/random>`

Current status: accepted legacy dialect.  
Risk: hides true upload identity and makes return matching depend on ad hoc
string stripping.  
Future action: formalize planned manual/client return deposit contract.

### S3-LH-003 — web/JSON partial return package

Current status: accepted as partial return evidence.  
Risk: may be mistaken for a full conversion result.  
Future action: lane-specific acquisition and artifact validation model.

### S3-LH-004 — `02_upload_queue/` as Section 2-looking path

Current status: physically old path, conceptually Section 3-owned.  
Risk: preserves the obsolete mental model that Section 2 owns physical chunks.  
Future action: storage/nomenclature compatibility shim.

### S3-LH-005 — normalized folder name as identity

Current status: fallback only.  
Risk: folder placement can lie, especially after manual/ad-hoc adoption.  
Future action: identity parser plus evidence manifest authority.

### S3-LH-006 — root/path-depth as identity substitute

Current status: tolerated old behavior.  
Risk: creates five-directory-deep distinctions and giant CSV path mediation.  
Future action: prefer project-scoped/canonical names and compact grouped reports.


### S3-LH-007 — report CSV as implicit identity registry

Current status: tolerated old reporting behavior.  
Risk: turns CSV files into the real identity authority, recreating heavy
orientation and path-mediation problems.  
Future action: keep reports compact/regenerable and make nomenclature/identity
parsers the authority for file meaning.


### S3-LH-008 — `current_return_status` as mixed state bucket

Current status: tolerated legacy report field.  
Risk: combines task, artifact, coverage, and normalization state into one label.  
Future action: replace internal decisions with explicit state tuple while keeping old report output compatible.

### S3-LH-009 — `retry_reason_code` as overloaded control signal

Current status: tolerated legacy control/report field.  
Risk: same text drives UI wording, command choice, and recovery class.  
Future action: replace internal policy with `RecoveryDecision` while mapping back to legacy fields.

### S3-LH-010 — manual/client/web returns bypass API state diagram

Current status: tolerated planned-manual lane behavior.  
Risk: system may wrongly expect API-like submit/poll/fetch states from manual returns.  
Future action: model planned manual acquisition as expected slot plus deposited return plus validation.



### S3-LH-011 — inline report-builder classification logic

Current status: being adapted through pure classifier wrappers.  
Risk: report output and recovery behavior are coupled in one function.  
Future action: use legacy-row adapters until report builders can be extracted safely.

### S3-LH-012 — external CSV labels differ from internal enum names

Current status: tolerated compatibility layer.  
Risk: cleaning enum names directly could break old CSV consumers, tests, or UI.  
Future action: keep explicit mapping between internal states and external report labels until a schema revision.

### S3-LH-013 — refetch/retry predicates are behavior gates

Current status: treated as command-behavior gates.  
Risk: a small classification change can spend tokens or skip a needed recovery.  
Future action: replace only after parity tests and explicit one-button state-machine policy.

### S3-LH-014 — active/pending API states lack timeout policy

Current status: known missing API lane policy.  
Risk: API one-button logic may wait forever or retry prematurely when upload/poll/download remains pending.  
Future action: define timeout/termination policy before command automation changes.

### S3-LH-015 — missing return lacks reupload-then-download orchestration plan

Current status: known missing API lane orchestration.  
Risk: system can identify a missing return but lacks a complete reupload, poll, fetch, validate loop for that item.  
Future action: design missing-item state-machine route after classifier integration stabilizes.


### S3-LH-021 — stable API operations vs unstable state judgement

Current status: operation handles defined without command execution.  
Risk: one-button UI may hide untested state/recovery assumptions if operations
and judgement are fused too early.  
Future action: keep operation descriptors stable and let the future
state-machine recommend among them.

### S3-LH-022 — chunk selection is project-scoped

Current status: explicit selector parsing supports project-local ordinals,
canonical chunk names, and legacy chunk IDs.  
Risk: numeric chunk selectors such as `3` or `003` become ambiguous outside a
selected project context.  
Future action: require project context before resolving selector tokens against
project files.

### S3-LH-023 — legacy individual buttons are compatibility operation surfaces

Current status: old CLI/button surfaces remain behavior authority.  
Risk: removing them too early blocks manual recovery while one-button state
logic is still incomplete.  
Future action: hide under an advanced panel only after named workflow options and
state recommendations are explicit.

### S3-LH-024 — state-derived bulk selectors are not stable yet

Current status: selectors like `all_failed`, `all_missing`, and
`all_refetchable` are rejected as future state-machine selectors.  
Risk: bulk selectors depend on incomplete state judgement and can spend tokens or
skip recovery incorrectly.  
Future action: add state-derived selectors after state-machine preview reports
are tested.

### S3-LH-025 — one-button API should mean a named workflow option

Current status: architecture.8 defines manageable non-executing workflow presets.  
Risk: one universal button can become too broad and silently absorb unrelated
cases.  
Future action: expose one-button UI as named fixed workflow options first, then
connect each option to state-machine recommendations deliberately.


### S3-LH-026 — API batch-failure termination policy is undefined

Current status: architecture9 records gate vocabulary only.  
Risk: future workflow may continue after failed batch without user awareness.  
Future action: define explicit gate before automatic multi batch continuation.  
Provenance: `architecture9_api_upload_workflow_plan_contract`.

### S3-LH-027 — token accommodation is upload planning, not recovery judgement

Current status: capacity planning helpers are pure and network free.  
Risk: state machine may mix token capacity with failure recovery.  
Future action: keep upload planning helpers separate from recovery recommender.  
Provenance: `architecture9_api_upload_workflow_plan_contract`.

### S3-LH-028 — manual upload can reuse partition and batch plan without API token state

Current status: lane contract declares manual can share plan but human owns middle states.  
Risk: api specific workflow may wrongly absorb manual lane.  
Future action: keep api upload plan and manual upload plan shareable but lane aware.  
Provenance: `architecture9_api_upload_workflow_plan_contract`.

### S3-LH-029 — one-button API means named workflow preset, not universal recovery

Current status: architecture8 presets and architecture9 workflow loops are non executing contracts.  
Risk: broad one button hides untested states.  
Future action: expose manageable fixed workflow options before state machine automation.  
Provenance: `architecture9_api_upload_workflow_plan_contract`.

### S3-LH-030 — handle provenance should live in durable handle files

Current status: dedicated api workflow handle md and json added.  
Risk: uncertain assumptions stay only in chat memory or inline code.  
Future action: deposit future uncertain api workflow assumptions in handle ledgers.  
Provenance: `user_architecture9_instruction`.

### S3-LH-031 — workflow foundation should stay above token-allocation details

Current status: architecture9 models workflow loops and lane contracts while reusing token helpers.  
Risk: patch may fill low level budget details before workflow and lane collaboration are clear.  
Future action: treat token allocation as one branch of upload workflow not the whole workflow.  
Provenance: `user_architecture9_instruction`.



### S3-LH-032 — downloaded API return naming is not yet canonicalized

Current status: architecture10 classifies return nomenclature without renaming.  
Risk: task ids or temporary filenames may become hidden identity authority.  
Future action: default downloaded returns to canonical return nomenclature after preview.  
Provenance: `user_architecture10_naming_instruction`.

### S3-LH-033 — normalized evidence folder naming may inherit legacy chunk names

Current status: architecture10 accepts legacy aliases and derives canonical targets.  
Risk: section4 and section5 may depend on old folder names without explicit alias map.  
Future action: canonical evidence folder name with legacy alias compatibility.  
Provenance: `user_architecture10_naming_instruction`.

### S3-LH-034 — retry/repartition returns need revision identity

Current status: architecture10 marks retry revision ambiguous as review required.  
Risk: same page range may produce multiple returns with unclear winner.  
Future action: explicit revision attempt policy before automatic adoption.  
Provenance: `user_architecture10_naming_instruction`.

### S3-LH-035 — return item image IDs may not be project/chunk scoped

Current status: architecture10 records image nomenclature as future proposal only.  
Risk: image and evidence files may collide or lose provenance after normalization.  
Future action: image evidence nomenclature contract under section3 evidence package.  
Provenance: `user_architecture10_naming_instruction`.

### S3-LH-036 — canonical target derivation should be observable before rename

Current status: architecture10 derives expected targets but does not rename or move files.  
Risk: silent rename could break legacy reports or section4 section5 paths.  
Future action: dry run nomenclature migration report before apply.  
Provenance: `user_architecture10_naming_instruction`.


## Return

When extracting Section 3, add code comments only as short pointers:

```python
# Legacy handle: S3-LH-002.
```

Keep detailed explanation here and in the JSON handle ledger.


### S3-LH-037 — dry-run recovery preview is advisory, not a command queue

Current status: architecture11 writes preview rows only.  
Risk: future ui or cli may treat preview rows as executable recovery steps.  
Future action: separate preview report from explicit apply or workflow driver patch.  
Provenance: `user_architecture11_preview_instruction`.


### S3-LH-038 — state-decision presentation must remain switchable and patchable

Current status: architecture11 adds preview profiles with mapping loader.  
Risk: changeable recovery judgement may harden into a giant fixed state object.  
Future action: keep profiles small and replaceable until real project states are exercised.  
Provenance: `user_architecture11_preview_instruction`.


### S3-LH-039 — recovery workflow routing profiles are prototype surfaces

Current status: architecture11 builtin profiles are observe only prototype safe and routing experiment.  
Risk: prototype route labels may be mistaken for final automation policy.  
Future action: promote only tested profiles and deprecate experimental profiles with patch notes.  
Provenance: `architecture11_api_recovery_preview`.

### S3-LH-040 — labour labels are insufficient unless movement is repeatable in code

Current status: architecture12 records lane movement contracts with stable mediating forms and repeatable code surfaces.  
Risk: checklist words such as labour workflow or stewardship may appear to solve the obstruction without producing repeatable app movement.  
Future action: require each future workflow row to name the code/report surface that can reproduce the movement.  
Provenance: `user_architecture12_mediation_instruction`.

### S3-LH-041 — mediating forms are more stable than changing labour descriptions

Current status: architecture12 separates practice labels from mediating forms such as partition plans token records operation handles nomenclature gates coverage reports and evidence packages.  
Risk: changing human descriptions may destabilize routes unless the mediating form remains visible under old practice overlap.  
Future action: evolve labour descriptions freely but keep migration under explicit mediating forms and mutation boundaries.  
Provenance: `user_architecture12_mediation_instruction`.

### S3-LH-042 — movement rehearsal binds project state before apply exists

Current status: architecture13 maps recovery preview rows to mediating forms and operation handles without apply.  
Risk: practice rows may be mistaken for executable commands or final state policy.  
Future action: require explicit apply patch and confirmation before any operation execution.  
Provenance: `user_architecture13_rehearsal_debugging_instruction`.

### S3-LH-043 — debugging mode protects situated investigation from premature route fixation

Current status: architecture13 adds debugging practice rows with required next debugging question.  
Risk: manual debugging movement may be flattened into failed automation or false rehearsal.  
Future action: promote debug rows to rehearsal only after observed state fits fixed mediating forms.  
Provenance: `user_architecture13_rehearsal_debugging_instruction`.

### S3-LH-044 — debug rows may graduate but must not be forced into fixed automation

Current status: architecture13 separates rehearsal and debugging confidence modes.  
Risk: fixed pattern recording can overfit old states and block real manual debugging.  
Future action: keep debug questions and practice mode visible until route stability is evidenced.  
Provenance: `user_architecture13_rehearsal_debugging_instruction`.

### S3-LH-045 — successful smoke test is not installation proof unless files were staged

Current status: architecture13 package policy keeps root version json overlay shape after arch12 manager dock issue.  
Risk: manager may smoke test unchanged repo if package shape plans or stages zero files.  
Future action: install managers must validate root version json and nonzero staged file plan before smoke or commit.  
Provenance: `arch12_manager_dock_handoff_note`.


### S3-LH-046 — temporary user-assistant patches require a recorded corridor before mutation

Current status: architecture14 emits candidate-only patch corridor rows before any override, manual deposit, evidence movement, report update, or cleanup exists.  
Risk: emergency fixes may silently change generated reports or chunk status and make later automation/debugging impossible to audit.  
Future action: require a staged patch ledger and explicit confirmation before any candidate can become an applied patch.  
Provenance: `user_architecture14_patch_corridor_instruction`.

### S3-LH-047 — status overrides and manual return deposits are different patch types

Current status: architecture14 separates status override candidates from manual return deposit candidates.  
Risk: changing system interpretation and changing material evidence availability have different danger levels but can look like the same manual fix.  
Future action: keep separate ledgers, evidence requirements, and gates for status interpretation versus return deposit.  
Provenance: `user_architecture14_patch_corridor_instruction`.

### S3-LH-048 — registered missing returns are not external orphans

Current status: architecture14 treats missing, failed, and not-there returns that belong to upload queue rows as registered return states.  
Risk: calling registered queue gaps orphans may bypass existing chunk identity and system nomenclature.  
Future action: reserve orphan/adoption for outside-register artifacts that require naming, porting, and report registration.  
Provenance: `user_architecture14_orphan_distinction`.

### S3-LH-049 — old reports remain historical; overrides live in a separate ledger

Current status: architecture14 records old-report stewardship boundaries without editing generated reports in place.  
Risk: direct report edits can erase the path by which a status was produced and break rehearsal/debug learning.  
Future action: represent corrections as override/deposit/stewardship rows, then regenerate downstream reports.  
Provenance: `user_architecture14_patch_corridor_instruction`.

### S3-LH-050 — external orphan/adoption is deferred until naming and report registration exist

Current status: architecture14 emits deferred rows for outside-register artifacts and does not adopt them.  
Risk: name matching alone may attach files without durable chunk identity, evidence policy, or report registration.  
Future action: define external adoption porting, canonical naming, alias records, and report registration before apply.  
Provenance: `user_architecture14_orphan_distinction`.

### S3-LH-051 — registered return coverage and page coverage are separate proof axes

Current status: architecture15 reports material return evidence and page coverage evidence separately before claiming success.  
Risk: a normalized or present return may be marked complete even when page coverage is unknown, missing, or truncated.  
Future action: require both axes or an explicit documented exception before future apply or completion logic.  
Provenance: `architecture15_return_coverage_normalization_practice`.

### S3-LH-052 — manual return deposit candidates are not deposited evidence

Current status: architecture15 links manual-deposit candidates but marks them candidate-only, not deposited evidence.  
Risk: candidate rows may be mistaken for material files and allow normalization or coverage logic to run without real input.  
Future action: introduce a separate staged deposit ledger and verification gate before material evidence becomes available.  
Provenance: `architecture15_return_coverage_normalization_practice`.

### S3-LH-053 — normalization rehearsal names input and output contracts without execution

Current status: architecture15 emits normalization practice rows with registered input and canonical output contracts.  
Risk: calling legacy normalization during practice would mix observation with file mutation and hide preconditions.  
Future action: add future staging or apply one normalization path at a time after contract patterns are stable.  
Provenance: `architecture15_return_coverage_normalization_practice`.

### S3-LH-054 — contradictory coverage proof enters debugging instead of fixed rehearsal

Current status: architecture15 routes conflicts between registered status, page coverage, artifact audit, and normalized evidence to debugging rows.  
Risk: fixed rehearsal may overwrite or ignore the source that reveals a real logic or stale-report problem.  
Future action: record which source was stale or misclassified, then promote repeated resolution patterns into logic fixes.  
Provenance: `architecture15_return_coverage_normalization_practice`.

### S3-LH-055 — repeated coverage and normalization practice patterns should feed logic fixes

Current status: architecture15 records success, failure, and debug pattern codes with feedback targets.  
Risk: temporary user-assistant fixes may repeat without updating automatic logic or preserving the reason.  
Future action: review repeated patterns before Arch.17 patch staging and promote major patterns into tested classification logic.  
Provenance: `architecture15_return_coverage_normalization_practice`.

### S3-LH-056 — age alone cannot determine evidence or report disposability

Current status: architecture16 classifies retention and lineage without cleanup authority.  
Risk: old or relocated artifacts may be removed even though they still carry evidence or audit value.  
Future action: require role, lineage, dependency, and retention proof before cleanup preview or apply.  
Provenance: `architecture16_evidence_report_risk_register`.

### S3-LH-057 — content duplication and evidentiary duplication are separate classifications

Current status: architecture16 records content matches and evidence-role matches as separate relationship axes.  
Risk: same bytes may be deleted even when copies carry different checkpoint, transport, active, or historical roles.  
Future action: require authority and role resolution before any duplicate cleanup action.  
Provenance: `architecture16_evidence_report_risk_register`.

### S3-LH-058 — safe report regenerability requires producer, inputs, and information equivalence

Current status: architecture16 records known producer/input contracts but keeps information equivalence unproven.  
Risk: a rerunnable command may produce a different report after inputs, logic, or version changed.  
Future action: record exact input state and equivalence policy before report cleanup or replacement.  
Provenance: `architecture16_evidence_report_risk_register`.

### S3-LH-059 — historical reports remain immutable and corrections use lineage or patch records

Current status: architecture16 emits report-conflict review rows without editing historical CSVs.  
Risk: in-place corrections erase how state was produced and break rehearsal, debugging, and audit history.  
Future action: stage future corrections in explicit patch or lineage ledgers, then regenerate downstream reports.  
Provenance: `architecture16_evidence_report_risk_register`.

### S3-LH-060 — repeated evidence and report debugging patterns should become tested logic fixes

Current status: architecture16 routes contradictions to review and feedback targets.  
Risk: user-assistant patches may repeat indefinitely without improving automatic classification.  
Future action: promote repeated reviewed patterns into tests and classifier/lineage fixes before Arch.17 staging.  
Provenance: `architecture16_evidence_report_risk_register`.

### S3-LH-061 — a staged intention is not an applied project-state change

Current status: architecture17 appends confirmed patch intentions to a durable plan ledger while every project-state apply gate remains closed.  
Risk: operators may interpret a staged row as proof that status or evidence has already changed.  
Future action: keep future apply commands separate, narrow, explicitly confirmed, and independently verified.  
Provenance: `architecture17_append_only_patch_staging`.

### S3-LH-062 — abandonment appends history instead of deleting the staged record

Current status: architecture17 derives abandonment from a later append-only event and retains the original stage.  
Risk: deleting or rewriting a stage would erase why the patch was considered and prevent failure/success pattern learning.  
Future action: preserve event history through future applied, verified, promoted, and superseded states.  
Provenance: `architecture17_append_only_patch_staging`.

### S3-LH-063 — status overrides and manual deposits require separate apply and rollback families

Current status: architecture17 records field/value rollback for status overrides and source/deposit rollback planning for manual returns.  
Risk: treating interpretation changes and material evidence movement as one patch action hides different collision, validation, and reversal hazards.  
Future action: implement at most one narrow apply family at a time after staging patterns are reviewed.  
Provenance: `architecture17_append_only_patch_staging`.

### S3-LH-064 — candidate or source drift blocks future apply review

Current status: architecture17 snapshots candidate meaning and manual source proof, then blocks changed or missing inputs.  
Risk: a staged patch may silently bind to a regenerated candidate ID or changed source artifact.  
Future action: require restaging after drift; never silently refresh a staged snapshot.  
Provenance: `architecture17_append_only_patch_staging`.

### S3-LH-065 — repeated staged patch patterns feed rehearsal and tested logic fixes

Current status: architecture17 validation rows point to return practice and logic-fix feedback targets.  
Risk: a permanent staging queue may become a substitute for correcting major automatic classification defects.  
Future action: review repeated reason/pattern codes and promote stable resolutions into tests before broad apply automation.  
Provenance: `architecture17_append_only_patch_staging`.

### S3-LH-066 — cleanup is a family of stewardship movements rather than one action

Current status: architecture18 separates routing suppression authority retirement historical preservation supersession and material-removal review.  
Risk: a generic cleanup flag may convert harmless visibility changes into destructive authority or material changes.  
Future action: keep movement codes and effect surfaces separate through any future staging and apply design.  
Provenance: `architecture18_registered_stewardship_transition_preview`.

### S3-LH-067 — a stewardship preview never grants transition authority

Current status: architecture18 records grounds blocks preservation obligations and judgment questions while stage mutation and apply gates remain closed.  
Risk: operators or downstream commands may treat a review row as permission to act.  
Future action: require a separate drift-validated staging and authorization contract for each future mutation family.  
Provenance: `architecture18_registered_stewardship_transition_preview`.

### S3-LH-068 — registered correspondence does not prove evidence coverage normalization or workflow re-entry

Current status: architecture18 emits these as separate movement proposals with independent grounds and blocks.  
Risk: a correctly named or queued manual return may be accepted without content page-range provenance or normalization proof.  
Future action: preserve the proof ladder and require each later transition to cite its own grounds.  
Provenance: `architecture18_registered_stewardship_transition_preview`.

### S3-LH-069 — proposal identity follows subject and movement while content hashes remain supporting evidence

Current status: architecture18 permits one subject to carry multiple proposals and keeps byte-identical artifacts distinct by subject provenance.  
Risk: hash-based collapse may erase different acquisition checkpoint transport or historical roles.  
Future action: retain subject identity provenance and movement code in future staging ids and compatibility checks.  
Provenance: `architecture18_registered_stewardship_transition_preview`.

### S3-LH-070 — unknown or contradictory stewardship relations enter debugging and basis drift requires regeneration

Current status: architecture18 emits first-class debugging questions and records proposal basis fingerprints at generation time.  
Risk: nearest-category coercion or stale previews may turn unresolved observations into incorrect fixed movements.  
Future action: compare basis fingerprints before future staging and promote repeated debug patterns into tested rules only after review.  
Provenance: `architecture18_registered_stewardship_transition_preview`.

