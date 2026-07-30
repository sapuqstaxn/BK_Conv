# Section 4 Correction Workbench CLI v0.9.3-beta2b3c2.1c-b.1-dock1

CLI-only evidence-led OCR/MinerU correction workbench.

Section 3 stabilizes MinerU return evidence. Section 4 consumes that evidence and creates auditable correction packets. The tool is not an auto-corrector: locator output is evidence, not approval.


## v0.9.3-beta2b3 C2.1c-b.1 dock-ingestion candidate

This candidate adds a separate current-Section-3 ingestion command while
leaving legacy `build-index` unchanged:

```bash
python section4_correction_workbench.py \
  build-index-from-dock \
  --project "<PROJECT>" \
  --input-dock "<PROJECT>/section4_input_dock.json"
```

The first corridor accepts exactly one indexing-enabled evidence unit.

Identity rules:

```text
chunk_id
  authoritative Section 3 conversion-object identity

evidence_unit_id
  explicit v0 compatibility alias of chunk_id

section3_unit_id
  optional broader upstream chapter/unit identity

input-dock unit_id
  Section-4-local compatibility handle

conversion-index row unit_id
  existing Section 4-generated row identity
```

`conversion_run_id` is nullable and means only an upstream conversion
execution. The exact validated indexing snapshot is identified by a required,
recomputed `index_input_sha256`.

The strict indexing extension requires:

```text
explicit contiguous page mapping
role-labelled evidence JSON
explicit include_in_index selection
artifact SHA-256 verification
hash-custody labels
coordinate declarations that may remain unknown
```

No production evidence role is selected by default. The Section 3 connector
must explicitly identify which published evidence JSON artifact participates in
indexing.

Outputs:

```text
08_correction_workbench/conversion_index.jsonl
08_correction_workbench/conversion_index_summary.csv
08_correction_workbench/index_input_receipt.json
```

The receipt is an audit result, not evidence authority. Input files are verified
before and after indexing and are never mutated.



## v0.9.3-beta2b3 C2.1c-a.7 scope

C2.1c-a.7 is a narrow deterministic-fixture evidence correction. It keeps the
C2.1c-a.6 source-view plan and laboratory harness, but makes converted evidence
selection semantic-family aware.

For the table fixture, the converted context now selects:

```text
table header
Markdown separator
affected row
```

rather than the shared one-line default. Fixture generation validates that the
selected table context contains the target column, target row, and target cell
value from the packaged converted Markdown.

This patch does not implement the production review-panel renderer, raw MinerU
visual-asset loading, Section 3 normalization, automatic correction, or patch
authority.



## v0.9.3-beta2b3 C2.1c-a.6 scope

C2.1c-a.6 is a **Gate 1 review-panel fixture and planning-contract patch**.
It does not implement the production review-panel renderer or the visual
contact-sheet renderer.

New command:

```bash
python section4_correction_workbench.py \
  build-review-panel-fixtures \
  --project "<PROJECT>" \
  --fresh
```

The command generates four deterministic fixture families:

```text
RP-FX-001  ordinary body text
RP-FX-002  Greek / inline math
RP-FX-003  table
RP-FX-004  diagnostic page context
```

Every fixture is qualified as:

```text
evidence_maturity = deterministic_gate1_fixture
canonical_book_project_acceptance = false
disableable = false
correction_authority = none
patch_authority = none
```

New authority and contract outputs:

```text
section4_input_dock.json
  read-only mapping of ready PDF/Markdown fixture evidence

semantic_render_manifest.jsonl
  trusted PDF-crop artifact authority

review_case_comparison_context.jsonl
  comparison readiness and maturity authority

review_panel_plan.jsonl
  selected-view and layout-planning authority only
```

`review_panel_plan.jsonl` may own:

```text
selected render-artifact IDs
primary / ordinary-context / recovery roles
semantic recipe ID/version
candidate slot metrics
detail actions
resolved five-control presentation settings
renderer routing
```

It may not recompute or alter:

```text
geometry trust
render readiness
comparison readiness
evidence maturity
diagnostic truth
duplicate grouping
correction authority
patch authority
```

Derived Gate 1 outputs:

```text
review_panel_plan.csv
review_panel_plan_report.md
review_panel_fixture_review.md
review_panel_fixture_review.html
review_panel_fixture_manifest.json
review_panel_gate1_fixture_package.zip
```

The HTML is a laboratory movement harness, not the production renderer. It
offers five candidate presentation controls only:

```text
density
bounded source/converted width balance
ordinary-context visibility
UI text size
provenance visibility
```

Raw MinerU visual-asset loading remains blocked. The table fixture uses trusted
source-PDF crops. MinerU visual assets require a future trusted adapter or
manifest row before a panel may reference them.


## v0.9.3-beta2b3 C2.1c-a.5 scope

C2.1c-a.5 is a narrow **fixture-qualification and Gate 5 readiness patch**.
It preserves the accepted direct source/converted comparison surface and adds
an immutable evidence-maturity qualification to the comparison-context
authority and every derived Markdown/HTML review surface.

Evidence maturity is independent from comparison readiness:

```text
comparison_ready
  the prepared comparison task contains sufficient source, converted, and
  issue context for reviewer judgment

evidence_maturity
  qualifies what that judgment may prove about fixture or project acceptance
```

Current maturity values are:

```text
production_candidate_unaccepted
deterministic_gate4_fixture
deterministic_gate1_fixture
provisional_fixture
```

All current values explicitly set:

```text
canonical_book_project_acceptance = false
disableable = false
```

A deterministic Gate 4 package may remain `comparison_ready` while visibly
stating:

```text
Deterministic Gate 4 fixture — validates reviewer movement only;
not canonical book-project acceptance evidence.
```

Build or export a deterministic movement fixture with:

```bash
python section4_correction_workbench.py   build-review-case-comparison-context   --project "<PROJECT>"   --all   --deterministic-gate4-fixture

python section4_correction_workbench.py   export-ocr-review-package   --project "<PROJECT>"   --request-ids "<REQUEST_ID>"   --comparison-deterministic-gate4-fixture
```

The qualification is not a reviewer-profile control and cannot be hidden or
canonically relabelled. It does not change comparison readiness, source
identity, trust, diagnostic truth, correction boundary, correction authority,
or patch authority.

One-line converted ranges are displayed as `Line N`; multi-line ranges remain
`Lines N–M`.

The future line/paragraph/block/page-band/page multi-scale review panel and the
C2.1c-b visual contact-sheet renderer remain deferred.


## v0.9.3-beta2b3 C2.1c-a.4 scope

C2.1c-a.4 is a narrow **comparison-review surface patch**. It converts the
existing comparison-readiness authority into portable reviewer-facing
Markdown and HTML projections. It does not implement the future multi-scale
review panel or the C2.1c-b visual contact-sheet renderer.

New derived outputs:

```text
review_case_comparison_index.csv
  compact derived case index

review_case_comparison_review.md
  portable comparison projection

review_case_comparison_review.html
  direct two-column source/converted comparison projection
```

Authority remains:

```text
review_case_comparison_context.jsonl
  comparison-evidence readiness authority

review_case_comparison_review.md / .html
  derived presentation only

semantic_contact_sheet_plan.jsonl
  contact-sheet planning authority

patch authority:
  none
```

The comparison surface consumes an existing source crop when one is already
available. Otherwise it provides an existing source-page/detail link. It does
not render or reinterpret line, paragraph, block, page-band, or page crops.
Those multi-scale views belong to the planned future **review panel**.

Production `comparison_ready` now requires:

```text
available source page
available converted artifact and resolvable context
available issue statement or suspected difference
stable request/issue identity
non-provisional fixture status
```

Raw or manually staged evidence may be generated with:

```bash
python section4_correction_workbench.py build-review-case-comparison-context \
  --project "<PROJECT>" \
  --all \
  --provisional-fixture
```

A complete provisional fixture receives:

```text
comparison_status = provisional_fixture_only
comparison_evidence_complete = true
comparison_ready = false
```

Converted character or line ranges are checked against the converted artifact.
Out-of-bounds claims block readiness instead of silently falling back to an
unverified snippet.

`export-ocr-review-package` includes the comparison authority, full/compact
projections, Markdown/HTML review surfaces, and the referenced source/detail
and converted artifacts. The package manifest records their counts and retains
the derived-presentation boundary.



## v0.9.3-beta2b3 C2.1c-a.3 scope

C2.1c-a.3 is a narrow **comparison-readiness and package-integrity patch**.
It does not add a visual contact-sheet renderer, correction generation, patch
authority, unrestricted profile controls, or package refactoring.

It adds:

```text
review_case_comparison_context.jsonl
  authority for whether a packaged review case contains enough source,
  converted-side, and issue context for conversion-quality judgment

review_case_comparison_context.csv
  complete tabular projection

review_case_comparison_context_report.md
  derived readiness report
```

The new authority is intentionally narrow:

```text
comparison readiness:
  yes

contact-sheet grouping/trust authority:
  no

patch or correction authority:
  no
```

New command:

```bash
python section4_correction_workbench.py build-review-case-comparison-context \
  --project "<PROJECT>" \
  --sandbox-run "<RUN_ID>" \
  --all
```

The resolver uses stable request/tile/issue identifiers and existing locator
request, locator result, issue-ledger, converted Markdown, and contact-sheet
plan artifacts. It does not infer a correction.

A non-diagnostic case is `comparison_ready` only when:

```text
the referenced source PDF page is available
converted snippet or converted context is available
issue statement or suspected-difference context is available
```

Allowed statuses:

```text
comparison_ready
missing_converted_output
missing_issue_statement
missing_source_page
diagnostic_context_only
```

Diagnostic-only cases remain non-authoritative and must carry a concrete reason,
blocker, or investigation question. Generic text such as `same evidence` is not
sufficient by itself.

`export-ocr-review-package` now always includes:

```text
review_case_comparison_context.jsonl
review_case_comparison_context.csv
review_case_comparison_context_report.md
```

Its package manifest records comparison row counts, status counts, ready counts,
package readiness, and before/after hashes of
`semantic_contact_sheet_plan.jsonl`.

Important validation boundary:

```text
The current controlled diagnostic package lacks real converted-side and issue
records. It is expected to remain blocked. Synthetic tests prove the contract
mechanically; Gate 4 must use a real representative comparison case before the
reviewer workflow can be accepted empirically.
```



## v0.9.3-beta2b3 C2.1c-a.2 scope

C2.1c-a.2 is a narrow **non-visual reviewer-context carry-through patch** on the accepted C2.1c-a.1 planning contract. It copies source `why_short` context into validated tile/member fields, resolves reviewer prompt wording and context visibility through the safe profile surface, and records detail-open capability independently from recommendation. It does not add a visual renderer.

```text
semantic_render/semantic_render_manifest.jsonl
+ semantic review profile
→ semantic_contact_sheet/semantic_contact_sheet_plan.jsonl
→ semantic_contact_sheet/semantic_contact_sheet_plan.csv
→ semantic_contact_sheet/contact_sheet_plan_summary.csv
→ semantic_contact_sheet/semantic_contact_sheet_plan_report.md
→ semantic_contact_sheet/semantic_contact_sheet_profile_template.yaml
```

Authority boundary:

```text
semantic_contact_sheet_plan.jsonl:
  typed planning authority

semantic_contact_sheet_plan.csv:
  full tabular projection

contact_sheet_plan_summary.csv:
  reviewer-facing derived projection only
```

Reviewer-context fields in the authority plan:

```text
tile_review_reason:
  exact `why_short` from the representative canonical render row

member_review_contexts:
  artifact-linked source layer, crop role, `why_short`, risk class, and review case

member_why_short:
  stable unique source reasons projected from member_review_contexts

review_prompt:
  reviewer-facing prompt resolved from profile labels

review_context_available:
  source-derived availability flag

detail_open_available:
  actual planned preview/fidelity capability

detail_open_recommended:
  independent physical/raster recommendation
```

The compact summary projects these fields from already validated authority rows. It does not reread the render manifest, select a representative, recompute grouping, or grant trust.

New/updated command:

```bash
python section4_correction_workbench.py build-semantic-contact-sheet-plan \
  --project "<PROJECT>" \
  --sandbox-run "<RUN_ID>" \
  --all \
  --review-profile "<PROFILE.yaml>"
```

The planner does not generate a visual contact sheet. It does not change source identity, canonical IDs, render rows, bbox trust, diagnostic truth, patch-review eligibility, correction boundaries, or correction authority. The canonical semantic render manifest is hashed before and after planning.

Physical readability and contact-sheet raster adequacy are independent:

```text
physical_readability_status:
  decides whether the planned physical panel is readable
  may influence standard-card versus full-width layout

contact_sheet_raster_status:
  describes PNG tile raster adequacy
  may recommend opening the full-size preview
  cannot change physical layout classification
```

Every tile includes an immutable correction-boundary badge:

```text
Review evidence only — not patch authority
```

Profiles may alter labels, prompts, review-context visibility, badge order, duplicate presentation, diagnostics placement, physical layout preferences, and warning thresholds. Profiles cannot rewrite source reasons or risk classes, and cannot alter trust, source identity, canonical IDs, diagnostic truth, patch authority, correction boundaries, detail capability, or manifest truth.

Safe reviewer-context knobs:

```yaml
display_labels:
  review_prompts:
    default: Inspect the selected evidence against its source context.
    inline_math_sensitive: Inspect the mathematical symbols and nearby source context.

contact_sheet:
  review_context:
    show_reason: true
    show_prompt: true
    show_risk_class: true
    member_reason_mode: collapsed_tiles  # always | collapsed_tiles | hidden
```

Compatibility aliases remain available for the C2.1c-a fields:

```text
render_duplicate_count → global_render_duplicate_count
member_count           → tile_member_count
semantic_group_count   → semantic_crop_group_count
min_raster_tile_height_px
  → preferred_raster_tile_height_px
role_priority
  → crop_role_priority
```


## v0.9.3-beta2b3-c1b.1 scope

C1-b.1 is a small post-validation schema cleanup. It makes `render_readiness_status` the authoritative current readiness field after bbox validation, updates `layer_status`/`primary_blocker` to match current readiness, and preserves original capture-plan values in `capture_plan_*` fields.

C1-b adds **semantic/text validation for C1-a converted bboxes**. It validates geometry-plausible PDF-point candidates against MinerU semantic overlap, PDF-native text/context where appropriate, and reviewer-visible family-specific trust rules. It still does **not** render semantic evidence crops.

New files:

```text
bbox_validation_manifest.jsonl
bbox_validation_summary.csv
bbox_validation_report.md
evidence_packets/<request_id>/bbox_validation_state.json
```

New command:

```powershell
python section4_correction_workbench.py validate-bbox-conversion ^
  --project "<PROJECT>" ^
  --sandbox-run "<RUN_ID>" ^
  --all
```

Trust boundary:

```text
T2_converted_geometry_plausible:
  geometry only; not render-ready

T3_converted_semantic_supported:
  some semantic/context support; needs review before rendering

T4_render_trusted / T5_render_trusted_high_confidence:
  geometry plus semantic/text/context validation passed
  bbox_trusted_for_render=true
```

Diagnostic boundary:

```text
D_bad_local_match may become diagnostic_render_ready after bbox validation,
but patch_candidate_allowed remains false.
```

OCR assistant should inspect `bbox_validation_report.md` because it lists the family-specific trust rules used for body text, title, inline math, interline equation, table, visual, index/list, auxiliary blocks, and unknown objects.


## v0.9.3-beta2b3-c1a scope

C1-a adds a **geometry-only bbox conversion checkpoint**. It attempts to convert capture-plan raw bboxes into candidate PDF-point bboxes, records hypotheses/validation/trust status, and updates capture-plan layer readiness fields. It still does **not** render semantic evidence crops.

New files:

```text
bbox_conversion_manifest.jsonl
bbox_conversion_summary.csv
bbox_conversion_report.md
evidence_packets/<request_id>/bbox_conversion_state.json
```

New command:

```powershell
python section4_correction_workbench.py build-bbox-conversion ^
  --project "<PROJECT>" ^
  --sandbox-run "<RUN_ID>" ^
  --all
```

Boundary:

```text
No ranker changes.
No semantic classification changes.
No crop or panel rendering changes.
No semantic evidence rendering.
T2 geometry-plausible conversions are not render-ready.
Only explicitly trusted T4/T5 conversions may become render-ready.
```

Swift C1-a test mode:

```powershell
python section4_correction_workbench.py run-ocr-sandbox-test ^
  --project "<PROJECT>" ^
  --run-id swift_c1a ^
  --requests "08_correction_workbench/locator_requests.jsonl" ^
  --limit 6 ^
  --batch-size 6 ^
  --fresh ^
  --no-crops ^
  --no-vector-crops ^
  --no-review-panels

python section4_correction_workbench.py export-ocr-review-package ^
  --project "<PROJECT>" ^
  --sandbox-run swift_c1a ^
  --include-all-packets
```

Inspect:

```text
bbox_conversion_manifest.jsonl
bbox_conversion_summary.csv
bbox_conversion_report.md
semantic_capture_plan_layers.jsonl
ocr_review_package_manifest.json
```



## v0.9.3-beta2b3-c0.2 hotfix scope

Beta2-b3-c0.2 is a small ergonomics hotfix on top of c0.1. It does not convert MinerU raw bboxes and does not render new semantic evidence crops.

Fixes:

```text
1. Export package manifest now counts secondary_blockers and all_blockers from both native JSON lists and legacy stringified lists.
2. Sandbox stdout/report/manifest now make --limit vs --batch-size explicit.
3. --batch-size is documented as processing chunk size only; it does not override request selection.
```

Swift test mode for OCR assistant:

```powershell
python section4_correction_workbench.py run-ocr-sandbox-test ^
  --project "<PROJECT>" ^
  --run-id swift_c0_2 ^
  --requests "08_correction_workbench/locator_requests.jsonl" ^
  --limit 6 ^
  --batch-size 6 ^
  --fresh ^
  --no-crops ^
  --no-vector-crops ^
  --no-review-panels

python section4_correction_workbench.py export-ocr-review-package ^
  --project "<PROJECT>" ^
  --sandbox-run swift_c0_2 ^
  --include-all-packets
```

This mode exercises index compatibility, locator selection, semantic state, capture plan, flattened layer exports, sandbox reporting, and export-manifest counts while skipping unaffected crop/panel rendering.


## v0.9.3-beta2b3-c0.1 scope

Beta2-b3-c0.1 fixes **capture-plan schema semantics and review ergonomics** on top of c0. It does not convert MinerU raw bboxes and does not render new semantic evidence crops.

New run-level files:

```text
semantic_capture_plan_layers.jsonl
semantic_capture_plan_layers.csv
```

These are flattened one-row-per-layer views for OCR assistant and spreadsheet-style review. They complement the request-centric nested `semantic_capture_plan.jsonl`.

Key clarity fields added to every planned layer:

```text
render_readiness_status
bbox_conversion_status
primary_blocker
secondary_blockers
all_blockers
loaded_policy_hash
resolved_capture_policy_hash
```

Important counting rule:

```text
planned_layers:
  selected layers under the current capture policy

blocked_layers:
  compatibility subset view of planned_layers

skipped_layers:
  separate unselected/optional candidate layers, not a subset of planned_layers

semantic_capture_plan_layers.jsonl/csv:
  flattened rows = planned_layers + skipped_layers
```

Prefer `semantic_capture_plan_layers.csv/jsonl` for filtering.

Sample semantic-probe fixture:

```text
sample_locator_requests.semantic_probe.jsonl
```

This is a template OCR assistant/dev can copy and edit into `08_correction_workbench/locator_requests.jsonl`.

Boundary:

```text
No ranker changes.
No semantic classification changes.
No crop/render/panel changes.
No MinerU raw-to-PDF bbox conversion yet.
No new semantic evidence rendering yet.
```


## v0.9.3-beta2b3b scope

Beta2-b3-b adds a **semantic capture-funnel planner**. It reads the MinerU semantic state layer from beta2b3-a/a1 and emits a non-rendering plan for which evidence layers should eventually be captured.

Boundary:

```text
Plans evidence layers only.
Does not render new semantic crops.
Does not change ranking.
Does not replace review panels.
Does not alter correction policy.
Does not treat MinerU raw bboxes as PDF render coordinates.
```

New run-level files:

```text
semantic_capture_plan.jsonl
semantic_capture_plan_summary.csv
semantic_capture_plan_report.md
capture_policy_resolution.json
```

New per-packet file:

```text
evidence_packets/<request_id>/semantic_capture_plan.json
```

Capture-plan statuses distinguish:

```text
planned_render_ready
planned_blocked
planned_metadata_only
planned_visual_asset_available
skipped_by_policy
skipped_by_budget
diagnostic_only_planned
not_applicable
missing_source
```

Important rule: `planned_blocked` is expected when a source-PDF crop would need raw-to-PDF bbox conversion. The planner records the evidence intent and blocker, but beta2b3-b does not render from untrusted MinerU raw coordinates.

### Build capture plan command

```powershell
python section4_correction_workbench.py build-capture-plan `
  --project "<PROJECT>" `
  --sandbox-run current24_beta2b3b `
  --all
```

Sandbox runs emit capture plans by default when semantic state is enabled:

```powershell
python section4_correction_workbench.py run-ocr-sandbox-test `
  --project "<PROJECT>" `
  --run-id current24_beta2b3b `
  --batch-size 5 `
  --resume
```

Disable only the capture plan:

```powershell
python section4_correction_workbench.py run-ocr-sandbox-test `
  --project "<PROJECT>" `
  --run-id current24_no_capture `
  --no-capture-plan
```

## Earlier beta2-b2 prototype panel command

### Prototype command

```powershell
python section4_correction_workbench.py render-review-panel-prototype `
  --project "<PROJECT>" `
  --sandbox-run current24_beta2 `
  --request-ids cur-017,cur-022 `
  --prototype-id vector_panel_draft_01 `
  --mode both `
  --fresh `
  --debug-overlays `
  --include-current-comparison
```

Full run:

```powershell
python section4_correction_workbench.py render-review-panel-prototype `
  --project "<PROJECT>" `
  --sandbox-run current24_beta2 `
  --all `
  --prototype-id vector_panel_draft_01 `
  --mode both `
  --fresh
```

Export with prototype visuals:

```powershell
python section4_correction_workbench.py export-ocr-review-package `
  --project "<PROJECT>" `
  --sandbox-run current24_beta2 `
  --include-panel-prototypes `
  --prototype-id vector_panel_draft_01
```

Important safety rule:

```text
production review_panel.html/png/pdf are untouched by beta2-b2
prototype outputs live under evidence_packets/<request_id>/panel_prototype/<prototype_id>/
```

## v0.9.3-beta2b1 scope

Beta2-b1 is a **safe contract/manifest draft**, not a production review-panel renderer rewrite. It keeps the beta panel renderer unchanged and adds the data contracts needed before beta2-b2 prototypes vector/composed panels.

Implemented in beta2-b1:

1. `candidate_crop_plan.csv`
2. `rendered_artifact_manifest.csv`
3. compatibility `crop_candidate_manifest.csv` with explicit `artifact_status`
4. per-packet `panel_model.json`
5. vector-preferred panel policy and relaxed-layout/overflow warnings in `panel_model.json`
6. `review_feedback.template.jsonl`
7. richer `profile_patch_proposals.template.jsonl`
8. export inclusion for the new manifests/templates
9. package manifest artifact counts and included profile hashes

Important: `review_panel.pdf` is **not** replaced in beta2-b1. The serious vector/composed PDF renderer should be prototyped separately from `panel_model.json` in beta2-b2.

## v0.9.3-beta2a scope

Beta2-a keeps the beta review-panel behavior and adds the safety/profile foundation requested by OCR assistant.

## v0.9.3-beta2a scope

1. fixes export manifest accounting for `--include-all-packets`
2. prevents broken `sandbox_run_manifest.json` references when direct sandbox-style routes are used
3. adds minimal sandbox manifests for direct `locate-requests --out-dir 08_correction_workbench/ocr_sandbox_runs/<run_id>` runs
4. adds `--batch-size` and `--resume` to `run-ocr-sandbox-test`
5. adds a resolved evidence-profile resolver with project/family/request override hierarchy
6. records `profile_id`, `profile_schema_version`, `profile_source`, `profile_hash`, and `request_override_id` in packet metadata, CSV summaries, and crop manifests

## v0.9.3-beta scope

v0.9.3-beta includes the v0.9.3-alpha sandbox/export integrity patch and adds review ergonomics:

1. semantic crop filenames such as `rank01_primary_reading_context_crop.png`
2. normalized `tight_evidence_crop` role, with `evidence_crop` kept as a backward-compatible alias
3. landscape review panels with fixed semantic slots
4. self-contained sandbox rerender flow
5. sandbox-local profile patch proposal/application
6. selected-request rerender with `--fresh`

No real project folder is required for the bundled tests. The OCR assistant remains the real-corpus tester/receiver.



## Beta2-b1 evidence manifest contract

Each sandbox run now writes:

```text
candidate_crop_plan.csv
rendered_artifact_manifest.csv
crop_candidate_manifest.csv
```

Use them this way:

```text
candidate_crop_plan.csv
  planned/skipped crop intentions and capture/display knobs

rendered_artifact_manifest.csv
  actual rendered artifacts, explicit statuses, preview/canonical flags

crop_candidate_manifest.csv
  backward-compatible projection with artifact_status added
```

Allowed artifact statuses:

```text
planned
rendered
skipped
deduplicated
error
missing_source
```

Artifact seriousness is explicit:

```text
locator_crop_contact_sheet.jpg
  preview/navigation only

locator_vector_contact_sheet.pdf
  serious overview/vector atlas

review_panel.html/png/pdf
  primary diagnosis surface, but beta2-b1 does not replace the legacy PDF renderer

individual vector crop sidecars
  canonical atomic evidence where available
```

## Beta2-b1 panel model contract

Each evidence packet now gets:

```text
evidence_packets/<request_id>/panel_model.json
```

The model is the future renderer contract. It records:

```text
stable semantic slots
vector-preferred sidecar paths
raster fallback preview paths
profile/header/layout knobs
overflow policy
warnings when a fixed slot/page division may make evidence unreadable
```

The current policy is deliberately flexible:

```text
strict_base_page_specs = false
overflow_policy = relax_page_specs_or_reduce_header_density
```

This means a future vector panel renderer should expand/reflow the panel or reduce header density when a vector crop would become unreadable, rather than forcing every page into a fixed division.

## OCR assistant feedback channels

Templates included:

```text
review_feedback.template.jsonl
profile_patch_proposals.template.jsonl
```

Feedback classes include:

```text
too_tight
too_broad
wrong_orientation
needs_table_profile
needs_formula_profile
panel_header_unreadable
sidecar_needed
vector_panel_needed
slot_too_small
other
```

## Core sandbox flow

```powershell
python section4_correction_workbench.py run-ocr-sandbox-test `
  --project "<PROJECT>" `
  --run-id weak5_v093_beta2b1 `
  --limit 24 `
  --batch-size 5 `
  --resume `
  --fresh
```

Sandbox runs are written to:

```text
08_correction_workbench/ocr_sandbox_runs/<run_id>/
```

The compatibility alias is still refreshed at:

```text
08_correction_workbench/ocr_sandbox_test/
```

## Resolved evidence profile records

The profile resolver applies knobs in this order:

```text
built-in default profile
  -> project evidence_profile.yaml
  -> family_overrides[family_id]
  -> request_overrides[request_id]
  -> temporary rerender patch
```

Each rendered packet records the resolved profile metadata:

```text
profile_id
profile_schema_version
profile_source
profile_source_chain
profile_hash
request_override_id
resolved_crop_knobs
resolved_panel_knobs
resolved_review_budget
```

This lets OCR assistant request knob changes without treating one crop size or one panel layout as globally correct.

## Export review package

```powershell
python section4_correction_workbench.py export-ocr-review-package `
  --project "<PROJECT>" `
  --sandbox-run weak5_v093_beta
```

or:

```powershell
python section4_correction_workbench.py export-ocr-review-package `
  --project "<PROJECT>" `
  --latest-sandbox-run
```

The exported zip includes `ocr_review_package_manifest.json` and selected `evidence_packets/<request_id>/` folders.

## Evidence packet layout

A typical request packet now contains names that explain rank, candidate role, and crop role:

```text
evidence_packets/<request_id>/
  metadata.json
  review_panel.html
  review_panel.png
  review_panel.pdf
  rank01_primary_reading_context_crop.png
  rank01_primary_reading_context_crop.pdf
  rank01_primary_tight_evidence_crop.png
  rank01_primary_tight_evidence_crop.pdf
  rank02_alternative_next_best_candidate_crop.png
```

`metadata.json` includes:

- `panel_layout`
- `semantic_role_slots`
- `crop_artifacts`
- `candidate_rank`
- `candidate_role`
- `crop_role`
- `artifact_path`
- `artifact_format`
- patch/diagnostic flags

## Review panel semantics

The panel is landscape-oriented and slot-based:

```text
[page_position_highlight] [reading_context_crop] [tight_evidence_crop]
```

Meaning:

- `page_position_highlight`: orientation/page-zone evidence
- `reading_context_crop`: main reviewer evidence
- `tight_evidence_crop`: local verification crop
- `next_best_candidate_crop` / `diagnostic_crop`: diagnostic-only support

`D_bad_local_match` and `E_not_located` are diagnostic-only and not patch-ready.

## Sandbox-aware profile patch workflow

Propose a request-level profile patch without applying it:

```powershell
python section4_correction_workbench.py propose-profile-patch `
  --project "<PROJECT>" `
  --sandbox-run weak5_v093_beta `
  --request-id cur-017 `
  --reading-context-lines-before 7 `
  --reading-context-lines-after 3 `
  --padding-pt 22 `
  --reason "OCR assistant says crop is too tight"
```

Apply proposed profile patches into the sandbox run profile:

```powershell
python section4_correction_workbench.py apply-profile-patches `
  --project "<PROJECT>" `
  --sandbox-run weak5_v093_beta `
  --patches "08_correction_workbench/ocr_sandbox_runs/weak5_v093_beta/profile_patch_proposals.jsonl"
```

Rerender only the affected request:

```powershell
python section4_correction_workbench.py render-evidence-panels `
  --project "<PROJECT>" `
  --sandbox-run weak5_v093_beta `
  --request-ids cur-017 `
  --fresh
```

`--fresh` deletes only selected request packet folders inside that sandbox run.

## Important files

```text
08_correction_workbench/
  OCR_ASSISTANT_QUICKSTART.md
  evidence_profile.yaml
  profile_patch_proposals.template.jsonl
  questions_for_ocr_assistant.md
  ocr_sandbox_runs/
    latest_sandbox_run.json
    <run_id>/
      sandbox_run_manifest.json
      sandbox_locator_requests.jsonl
      locator_results.jsonl
      locator_results.md
      locator_results_summary.csv
      crop_candidate_manifest.csv
      low_coverage_review_table.csv
      vector_render_errors.jsonl
      ocr_sandbox_test_report.md
      evidence_packets/
```

## Test status

The bundled test suite uses synthetic temporary projects and does not require a real corpus folder.

Expected validation:

```text
Ran 33 tests

OK
```


## v0.9.3-beta2b3-a — MinerU Semantic Evidence State Layer

This version adds a state-only MinerU semantic evidence layer before any future crop/panel rendering changes.

New run-level files:

```text
mineru_semantic_index.jsonl
semantic_anchor_map.jsonl
semantic_evidence_state.jsonl
semantic_mismatch_warnings.jsonl
semantic_state_summary.csv
semantic_state_report.md
mineru_source_availability.json
```

New per-packet files:

```text
evidence_packets/<request_id>/semantic_state.json
evidence_packets/<request_id>/semantic_mismatch_warnings.jsonl
```

Sandbox runs emit semantic state by default:

```powershell
python section4_correction_workbench.py run-ocr-sandbox-test --project "<PROJECT>" --run-id current24_beta2b3a --batch-size 5 --resume
```

Rebuild semantic state without rerunning locator/rendering:

```powershell
python section4_correction_workbench.py build-semantic-state --project "<PROJECT>" --sandbox-run current24_beta2b3a --all
```

Boundary: this patch does not change ranking, crop rendering, panels, or correction policy. Its purpose is to let OCR assistant inspect whether each request points to the right MinerU semantic object and evidence family before requesting visual artifacts.


## v0.9.3-beta2b3-a1 semantic-state stabilization

This patch is a small safety update on top of beta2b3-a. It keeps the semantic-state-only boundary: no locator, crop, panel, prototype, or correction-policy behavior is changed.

Main fixes:

- README/version string now matches the package.
- MinerU semantic rows preserve raw bbox provenance separately from trusted PDF-point render bboxes.
- Page-boundary/page-split warnings require trusted page size and PDF-point bbox data.
- Semantic anchoring records both the matched low-level node and a stronger parent/overlay node when available, especially for title/content-list-v2 overlays.


## C2.0 ergonomic compact review CSV

`build-semantic-review-packets` now writes both the full provenance/debug packet table and a compact OCR-facing table:

- `semantic_review_packets.csv` — full debug/provenance table
- `semantic_review_packets_compact.csv` — selected reviewer columns with short explanations
- `semantic_review_packet_column_catalog.csv` — editable column buffet/profile for future compact CSV customization

Compact columns can be customized with `--compact-review-columns` or `--compact-column-profile`.


## C2.0 reviewer-editable profile surface

The semantic review-packet contract remains canonical, but review ergonomics can now be mediated through a reviewer-editable profile.

`build-semantic-review-packets` writes:

- `semantic_review_profile_template.yaml` — safe reviewer-editable profile template
- `semantic_review_profile_applied.json` — exact profile name/hash and effective options
- `semantic_review_profile_report.md` — readable safety/ergonomics summary

Example:

```bash
python section4_correction_workbench.py build-semantic-review-packets \
  --project "<PROJECT>" \
  --sandbox-run "<RUN_ID>" \
  --all \
  --review-profile semantic_review_profile.yaml
```

Reviewer profiles may adjust compact columns, labels, display order, row visibility, sorting, grouping hints, duplicate crop-group collapsing, and display-only review hints.

They may not override trust, bbox, validation, render-readiness, or patch-authority fields. Unsafe override surfaces are rejected.


## C2.1a semantic render adapter contract

`build-semantic-render-plan` is the non-rendering bridge between accepted C2 semantic review packets and the inherited PDF crop renderer.

```bash
python section4_correction_workbench.py build-semantic-render-plan \
  --project <project> \
  --sandbox-run <run_id> \
  --all
```

It reads `semantic_review_packets.jsonl` and emits:

```text
semantic_render_adapter_plan.jsonl
semantic_render_adapter_plan.csv
semantic_render_adapter_plan_report.md
```

Each adapter row is one semantic packet × renderer crop role. It includes a renderer-compatible `adapter_match_object` with the old crop renderer fields such as `crop_bbox_pdf`, `crop_pdf_source`, `crop_pdf_doc_page_index`, and `crop_role`.

C2.1a does not render PDF crops. It also does not grant text-correction authority. Reviewer profiles may tune effective crop-role preferences through `crop_preferences`, but cannot override bbox trust, render-readiness, coordinates, or patch authority.

## C2.1c-b.0 review-panel renderer contract validation

C2.1c-b.0 adds contract validators and deterministic status fixtures. It does
not draw production review panels.

```bash
python section4_correction_workbench.py   build-review-panel-renderer-contract-fixtures   --project "<PROJECT>"   --fresh
```

Outputs include:

```text
08_correction_workbench/review_panel_renderer_contract/
  review_panel_renderer_input.json
  contract_fixture_manifest.json
  scenarios/
08_correction_workbench/review_panel_renderer_contract_fixtures.zip
```

The contract enforces:

```text
exact plan/status parity
required panel furniture
no renderer-created evidence
authority and profile hash pinning
per-slot vector/raster fallback reporting
complete / partial / blocked / failed aggregation
package-relative link validation
renderer non-authority
```

The renderer contract consumes `review_panel_plan.jsonl`; it does not select
views or recalculate trust, comparison readiness, evidence maturity, diagnostic
truth, grouping, correction authority, or patch authority.

Current bundled regression status:

```text
167 tests passed
24 parameterized subtests passed
```

## C2.1c-b.1 deterministic HTML renderer prototype

Build the deterministic Gate 1 fixtures, consume the accepted B0 renderer
contract, and generate an HTML-only laboratory review surface:

```bash
python section4_correction_workbench.py   render-review-panel-html-prototype   --project /path/to/project   --fresh
```

Outputs under `08_correction_workbench/review_panel_html_prototype/package/`:

```text
review_panel.html
review_panel_renderer_input.json
review_panel_render_status.jsonl
package_link_report.json
review_panel_html_prototype_manifest.json
authorities/
evidence/
```

The prototype:

```text
- renders only plan-authorized slots and panel furniture;
- uses plan-authorized PNG previews for inline HTML when PDF is planned;
- records every fallback per slot;
- validates exact plan/status parity and package-relative links;
- preserves evidence maturity and correction-boundary furniture;
- does not select views or recompute trust/readiness/maturity/authority;
- is not production UI or final visual design.
```

