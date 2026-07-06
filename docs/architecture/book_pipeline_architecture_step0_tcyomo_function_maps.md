# Book Pipeline Architecture Step 0 — TCYMO Function Maps

Status: Draft for architecture review and development re-entry  
Prepared after: failed `3.4.8.9-pre.1` installation and architecture-assistant review  
Purpose: make future patch work locally editable and mentally offloadable before feature work continues  
Primary next decision: approve the map boundaries before any package skeleton or Section 3 extraction patch

---

## 0. TCYMO use in this packet

This packet uses TCYMO movement cells as a development-navigation form, not as a rigid documentation ritual.

Each movement cell has:

```yaml
cell:
  stem: why this pressure exists
  branch: differentiated handles, objects, warnings, routes, and false friends
  return: what changed, what remains unresolved, and how to safely re-enter
```

For Book Pipeline architecture work, this becomes:

```yaml
movement_cell:
  stem:
    - section pressure
    - historical contradiction
    - why re-entry currently costs too much
  branch:
    - responsibilities
    - non-responsibilities
    - read/write artifacts
    - dependency boundaries
    - danger zones
    - false friends
    - tests
  return:
    - stable principle
    - unresolved contradiction
    - next safe patch route
```

The goal is **mental offload**: a developer or future assistant should be able to modify one section without reloading the whole monolith.

---

## 1. Current contradiction

```yaml
current_pressure:
  local_patch_goal: "modify one section safely"
  actual_cost: "spend ~10 minutes re-orienting through the whole monolith"
  observed_failure: "new Section 3 module was referenced by book_pipeline.py but skipped by manager install"
  deeper_failure: "development structure, installer contract, CLI surface, tests, and section ownership are not aligned"
```

The immediate installation failure was concrete:

```text
book_pipeline.py imported section3_api_orchestration.py
manager installer did not install section3_api_orchestration.py
unittest import failed with ModuleNotFoundError
```

The deeper pressure is structural:

```text
book_pipeline.py currently acts as:
- CLI parser and dispatcher
- project IO kernel
- source PDF intake
- virtual book structure builder
- physical MinerU conversion exchange
- return ingestion and evidence normalization
- storage/migration/audit tool
- final assembly tool
- Streamlit command target
- report/schema registry
```

That design makes local correction expensive. Every patch risks touching unrelated concepts.

---

# Movement Cell A — Section 3 Conversion-Exchange Function Map

```yaml
cell_id: section3_conversion_exchange_map
status: architecture_step0_required
priority: high
section_name: section3_conversion_exchange
old_names:
  - section3_mineru
  - MinerU API / returns
  - physical upload queue
reason_for_name:
  - "Section 3 is not only MinerU API."
  - "It owns the full concrete conversion exchange route."
mental_offload_goal:
  - "A Section 3 developer should not need to load Section 2 semantics, Section 5 assembly, or manager code unless changing a declared boundary."
```

## A.1 Stem pressure

Section 3 is where the app’s contradictions became sharpest.

It owns the concrete route:

```text
source PDF pages
→ conversion partition plan
→ physical upload PDFs
→ upload queue / API request batches
→ MinerU/manual/client/web returns
→ return identity
→ local ZIP/artifact validation
→ page coverage
→ normalization / active evidence package
→ ready-for-correction and ready-for-assembly state
```

Section 3 forced modularization because it concentrated too many cross-cutting concerns:

```text
identity
page ranges
physical files
token budgets
API state
download state
artifact validity
normalization state
recovery classes
report no-duplication policy
legacy upload queues
```

This is why Section 3 should be the first extraction target and the stress test for shared contracts.

But Section 3 should **not** become the new monolith.

Stable principle:

```text
Section 3 is the proving ground for shared contracts.
Shared contracts live in shared/.
Section 3 owns concrete conversion identity and lifecycle.
```

## A.2 Branch map — ownership

### Section 3 owns

```text
physical PDF upload partitions
02_upload_queue compatibility storage
section3_upload_partition_plan.csv
upload_manifest.csv compatibility projection
API token/campaign/request-batch planning
MinerU API submit/poll/fetch
download refetch planning
conversion retry planning
manual/client/web/API return ingestion
return identity resolution
local ZIP/artifact validation
page coverage status
normalization/adoption into 04_normalized_mineru
active evidence package creation
Section 3 recovery classes
legacy upload queue adoption, later
```

### Section 3 does not own

```text
semantic chapter model
table-of-contents interpretation
final book assembly order
image semantic classification / QED decisions
broad storage deletion
manager install/update mechanics
global CLI parser policy
generic CSV/JSON IO mechanics
generic no-duplication report policy
```

### Section 3 may read as guidance

```text
01_plan/chapter_plan.csv
01_plan/chapter_source_preview.csv
00_source_pdf/*
project_storage_layout.json
```

But reading guidance is not the same as owning physical conversion decisions.

## A.3 Branch map — artifact contract

| Artifact | Writer | Readers | Meaning | Mutation rule |
|---|---|---|---|---|
| `01_plan/section3_upload_partition_plan.csv` | Section 3 | Section 3, UI, tests | Active physical partition authority | Section 3 only |
| `01_plan/upload_manifest.csv` | Section 3 compatibility layer | old tools, return matching | Compatibility projection / legacy source during adoption | Section 3 only after architecture pass |
| `02_upload_queue/**` | Section 3 | user/manual upload, API submit | Physical upload PDFs | Section 3 only |
| `01_plan/section3_api_token_pool.csv` | Section 3 UI/CLI | Section 3 | Non-secret token budget pool | Section 3 only |
| `01_plan/section3_api_campaign_plan.csv` | Section 3 | UI/reports | Planned token allocation | Generated, do not hand-edit unless declared |
| `01_plan/section3_api_request_batch_plan.csv` | Section 3 | UI/reports | API request batch plan | Generated |
| `03_return_inbox/api/**` | Section 3 | Section 3, evidence index | Raw API return checkpoint | Section 3 only |
| `03_return_inbox/client/**` | User / Section 3 ingest | Section 3 | Client/manual return source | Section 3 ingest owns adoption |
| `04_normalized_mineru/<chunk>/` | Section 3 | Section 4, Section 5 | Active normalized/evidence package | Section 3 writes, downstream reads |
| `01_plan/return_identity_manifest.csv` | Section 3 | Section 4, Section 5 | Return identity authority | Section 3 writes |
| `07_reports/section3_*` | Section 3 | UI, developer, future assistant | Section-local reports | Section 3 writes |
| `07_reports/section3_chunk_page_range_handles.csv` | Section 3 | legacy adoption, debugging | Handle inventory for `p0001-p0040` pattern | Generated, read-only |

## A.4 Branch map — identity contract

Section 3 identity should not rely on a single field.

```yaml
identity_contract:
  chunk_id:
    role: durable project-local conversion chunk identity
    required: true
    example: "003__mineru_p0081-p0120__moderate"
  page_range_handle:
    role: parseable locator embedded in names
    required_for_new_chunks: true
    regex: "p(?P<start>\\d{4})-p(?P<end>\\d{4})"
    example: "p0081-p0120"
  source_page_start:
    role: authoritative numeric coordinate
    required: true
  source_page_end:
    role: authoritative numeric coordinate
    required: true
  page_count:
    role: sanity check and token budget planning
    required: true
  partition_revision:
    role: distinguish repartition/downscale attempts
    required_now: false
    future_example: "r02"
  source_pdf_fingerprint:
    role: guard against wrong source PDF revision
    required_now: false
    future_example: "sha256:..."
```

Recommended naming contract:

```text
{ordinal}__{source_or_profile}_p{start:04d}-p{end:04d}__{quality_or_profile}
```

Examples:

```text
001__mineru_p0001-p0040__moderate
002__mineru_p0041-p0080__moderate
003__mineru_p0081-p0120__moderate_r02
```

Important distinction:

```text
page_range_handle = global locator pattern
chunk_id = durable conversion identity
source_page_start/end = authoritative numeric coordinates
```

Do not make `p0001-p0040` alone the sole identity, because future repartitions may share a page range but differ by PDF revision, quality profile, or recovery attempt.

## A.5 Branch map — internal module candidates

These are future extraction targets, not immediate patch files.

```text
book_pipeline_core/
  sections/
    section3_conversion_exchange/
      __init__.py
      CONTRACT.md
      commands.py
      models.py
      chunk_identity.py
      upload_partitions.py
      upload_manifest_compat.py
      api_tokens.py
      api_orchestration.py
      api_submit_poll_fetch.py
      return_ingestion.py
      return_identity.py
      artifact_validation.py
      page_coverage.py
      normalize_returns.py
      recovery_classes.py
      legacy_adoption.py
      reports.py
      tests_contract.md
```

Proposed rule:

```text
commands.py is the only public import surface for CLI.
reports.py is the only public report schema surface.
models.py owns dataclasses / typed rows / constants.
Internal modules do not import Streamlit.
```

## A.6 Branch map — function clusters to extract first

### Pure first: safe to extract early

```text
chunk_id parsing
page_range_handle parsing
page count derivation
token-budget allocation
API request grouping
report row construction
status classification helpers
```

### IO second: extract after shared IO is stable

```text
read/write section3 reports
resolve upload PDF path
discover return inbox observations
inspect local API ZIP
normalize return folder
update upload manifest compatibility rows
```

### Command wrappers last

```text
section3-build-upload-partitions
section3-api-plan
section3-api-run-upload-partitions
section3-api-refetch-downloads
section3-api-retry-conversions
section3-return-status
section3-reupload-queue
normalize-api-returns
```

## A.7 Branch map — Section 3 danger zones

```yaml
danger_zones:
  chunk_id:
    risk: "breaks return identity, evidence folder names, Section 4/5 readers"
    mutation_rule: "only through chunk_identity.py after extraction"
  upload_index:
    risk: "old manifest compatibility and manual upload ordering"
    mutation_rule: "compatibility layer only"
  unit_id:
    risk: "old Section 2 assumptions leak into physical chunks"
    mutation_rule: "do not treat as physical authority"
  page_start_page_end:
    risk: "coverage, token budgets, assembly order, and legacy adoption break"
    mutation_rule: "numeric fields are authoritative; filename handle is sanity check"
  normalized_folder_name:
    risk: "Section 4 evidence and Section 5 assembly break"
    mutation_rule: "return_identity layer owns mapping"
  api_state:
    risk: "task done mistaken for usable return"
    mutation_rule: "must remain distinct from artifact and normalization state"
  downloaded_zip:
    risk: "ZIP present mistaken for usable return"
    mutation_rule: "artifact validation required"
  report_schema:
    risk: "downstream UI/tests silently read wrong fields"
    mutation_rule: "section-local schema version and tests"
  manager_install_contract:
    risk: "module extracted but not installed"
    mutation_rule: "required files/import smoke before install acceptance"
```

## A.8 Branch map — false friends

```text
"chapter" ≠ upload chunk
"upload_manifest.csv" ≠ final physical authority after adoption
"API done" ≠ ZIP downloaded
"ZIP downloaded" ≠ ZIP valid
"full.md exists" ≠ evidence complete
"normalized folder exists" ≠ page coverage complete
"file name contains page range" ≠ authoritative identity by itself
"Section 3 module extracted" ≠ manager can install it
```

## A.9 Branch map — local re-entry tests

A Section 3-only patch should be able to run:

```powershell
python -c "import book_pipeline"
python -c "import book_pipeline_core"
python -m unittest tests.test_section3_conversion_exchange -v
python book_pipeline.py section3-api-plan --project "<fixture>" --scope upload-queue --dry-run
```

After extraction, the patch author should not need to run Section 5 assembly tests unless Section 3 exports changed.

## A.10 Return — next safe route

```yaml
return_state:
  stable_principle:
    - "Section 3 owns concrete conversion exchange."
    - "Section 2 is virtual/advisory."
    - "Shared mechanics are not Section 3-owned, but Section 3 stress-tests them first."
  unresolved:
    - "How much of upload_manifest.csv remains compatibility projection versus legacy source?"
    - "When to add source_pdf_fingerprint?"
    - "How to introduce partition_revision without breaking current chunk identities?"
  next_safe_patch:
    - "Do not extract Section 3 yet."
    - "First land manager/package skeleton and import contract."
    - "Then extract pure Section 3 helpers behind old CLI names."
```

---

# Movement Cell B — Shared Artifact / Danger-Zone Map

```yaml
cell_id: shared_artifact_danger_zone_map
status: architecture_step0_required
priority: high
owner: future book_pipeline_core/shared
mental_offload_goal:
  - "A local section edit should know which shared artifacts are safe to touch, read-only, or forbidden."
```

## B.1 Stem pressure

The monolith hides shared contracts inside functions scattered across `book_pipeline.py`.

This causes hidden coupling:

```text
CSV helpers are used everywhere.
Path helpers silently decide storage layout.
Report writers decide whether outputs are spammy or compact.
Naming helpers decide whether Section 3, 4, and 5 agree on identity.
CLI parser changes can break unrelated commands.
Manager install rules can invalidate code extraction.
```

A developer cannot mentally offload because the shared layer is implicit.

Therefore we need an explicit shared map.

## B.2 Branch map — shared layer candidates

Shared layer should contain boring, stable mechanics only.

```text
book_pipeline_core/
  shared/
    __init__.py
    csv_io.py
    json_io.py
    paths.py
    report_policy.py
    naming.py
    schema_tools.py
    project_context.py
    pdf_utils.py
    diagnostics.py
```

### `shared/csv_io.py`

Owns:

```text
read_csv
write_csv
write_csv_preserve_fields
CSV dialect safety
UTF-8-sig handling
```

Does not own:

```text
section-specific field lists
section-specific schema meanings
```

### `shared/report_policy.py`

Owns:

```text
non-duplication report policy
grouped status rows
path root grouping
optional verbose debug logs
```

Does not own:

```text
what Section 3 coverage means
what Section 5 assembly means
what Section 6 cleanup means
```

### `shared/naming.py`

Owns:

```text
sanitize_name
natural_key
page_range_handle parser
safe filename tools
```

Does not own:

```text
issuing Section 3 chunk_id
choosing assembly display titles
```

### `shared/paths.py`

Owns:

```text
project-relative path conversion
role_path helper
path_is_inside safety
storage role lookup
```

Does not own:

```text
choosing what evidence folder should be active
cleanup deletion policy
```

### `shared/schema_tools.py`

Owns:

```text
schema version utility
field preservation helpers
missing-field report helpers
```

Does not own:

```text
one giant global schema registry
```

Avoid a giant `schema.py`. That would recreate the monolith.

## B.3 Branch map — mutation rights table

| Artifact / Area | Writer | Readers | Shared role | Mutation rule |
|---|---|---|---|---|
| `VERSION.json` | manager / patch author | manager, app, tests | version discovery | Required files and install roots must be validated |
| `book_pipeline.py` | architecture/CLI patch | users, manager, tests | compatibility shim | Should shrink over time |
| `book_pipeline_core/**` | package patches | app, CLI, tests | real logic package | Manager must install recursively |
| `book_pipeline_milestone3_4_pipeline_app.py` | UI patches | users | Streamlit shell | Should delegate to UI panels later |
| `01_plan/chapter_plan.csv` | Section 2 | Section 3/5 | virtual structure guide | Section 3 reads only |
| `01_plan/section3_upload_partition_plan.csv` | Section 3 | Section 3/UI/tests | physical conversion plan | Section 3 writes |
| `01_plan/upload_manifest.csv` | Section 3 compat | old routes, Section 3 | compatibility projection | Section 3 writes after adoption |
| `02_upload_queue/**` | Section 3 | API/manual upload | physical PDFs | Section 3 writes |
| `03_return_inbox/**` | Section 3 ingest / user | Section 3 | raw return checkpoint | Section 3 writes/adopts |
| `04_normalized_mineru/**` | Section 3 | Section 4/5 | normalized evidence | Section 3 writes, downstream reads |
| `05_review/**` | Section 4 / review tools | user, Section 5 | correction workbench | Section-local ownership |
| `06_assembled/**` | Section 5 | user, review tools | final book output | Section 5 writes |
| `07_reports/section3_*` | Section 3 | UI/dev/user | Section 3 reports | Section 3 writes |
| `07_reports/section5_*` | Section 5 | UI/dev/user | Section 5 reports | Section 5 writes |
| `07_reports/debug/**` | sections/shared | developer only | optional verbose logs | off by default |

## B.4 Branch map — global no-duplication policy

No-duplication policy should be shared because it affects every report.

Policy:

```text
Default reports:
  grouped
  compact
  no repeated full root paths
  no per-image/per-file spam unless explicitly requested

Debug reports:
  optional
  compressed or clearly under 07_reports/debug/
  not used as normal UI surface
```

Example:

Bad:

```text
one row per image with full source path and full destination path repeated 20,000 times
```

Good:

```text
operation_group_id
source_group
dest_group
file_count
total_bytes
status
notes_code
```

Section-local modules still own what their statuses mean.

## B.5 Branch map — manager / install contract

Manager must become package-aware before extraction.

Required install contract:

```yaml
manager_install_contract:
  allow_files:
    - "book_pipeline.py"
    - "book_pipeline_milestone3_4_pipeline_app.py"
    - "launcher.py"
    - "VERSION.json"
    - "README*.md"
    - "tests/**"
  allow_roots:
    - "book_pipeline_core/**"
  hard_checks_before_install:
    - "all VERSION.json.required_files exist in ZIP"
    - "all VERSION.json.required_roots exist in ZIP when declared"
    - "all files required by imports are allowed by installer"
  smoke_tests_after_install:
    - "python -c \"import book_pipeline\""
    - "python -c \"import book_pipeline_core\""
    - "python -m py_compile book_pipeline.py book_pipeline_milestone3_4_pipeline_app.py"
    - "python -m unittest discover -s tests -v"
```

Recommended `VERSION.json` extension:

```json
{
  "required_files": [
    "book_pipeline.py",
    "book_pipeline_milestone3_4_pipeline_app.py",
    "launcher.py"
  ],
  "required_roots": [
    "book_pipeline_core"
  ],
  "install_allow_roots": [
    "book_pipeline_core",
    "tests"
  ],
  "smoke_imports": [
    "book_pipeline",
    "book_pipeline_core"
  ]
}
```

## B.6 Branch map — CLI dispatch contract

Avoid plugin discovery for now.

Recommended:

```text
book_pipeline.py
  imports build_parser from book_pipeline_core.cli.parser
  calls dispatch

book_pipeline_core/cli/parser.py
  centrally registers old command names

book_pipeline_core/sections/<section>/commands.py
  provides command functions
```

Reason:

```text
central parser = visible command contract
section commands = local logic ownership
no plugin magic = fewer hidden import failures
```

## B.7 Branch map — Streamlit UI contract

Current app is still too command-heavy.

Future target:

```text
book_pipeline_milestone3_4_pipeline_app.py
  imports panels
  handles workspace/project selection only

book_pipeline_core/ui/
  section2_panel.py
  section3_panel.py
  section5_panel.py
  reports_panel.py
```

UI panels should call CLI commands or section service functions through a narrow adapter.

Do not mix UI state, CLI command construction, and section logic in one long block.

## B.8 Branch map — cross-section false friends

```text
shared helper = stable low-level utility, not domain owner
schema utility = schema mechanics, not global schema god-file
path helper = resolves paths, does not decide ownership
report writer = writes rows, does not define section meaning
CLI parser = command contract, not business logic
manager allowlist = architecture boundary, not deployment detail
```

## B.9 Branch map — minimal smoke tests

Every architecture patch must include these tests:

```powershell
python -c "import book_pipeline"
python -c "import book_pipeline_core"
python -m py_compile book_pipeline.py book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

Manager should fail before install if required package roots are missing.

## B.10 Return — next safe route

```yaml
return_state:
  stable_principle:
    - "Shared owns boring mechanics."
    - "Sections own domain meanings."
    - "Manager install contract is part of architecture, not a side concern."
  unresolved:
    - "Exact VERSION.json schema extension."
    - "How much backwards compatibility is needed for old manager versions?"
    - "Whether tests should be split section-local after skeleton patch."
  next_safe_patch:
    - "Architecture Patch 1: package skeleton + manager contract + smoke imports, no behavior movement."
```

---

# 2. Architecture Step 1 patch boundary

The next patch should **not** move Section 3 behavior yet.

```yaml
architecture_patch_1:
  name: "book_pipeline_milestone3_4_8_9_architecture_1_package_contract_patch"
  behavior_change: false
  allowed_changes:
    - "add book_pipeline_core/ empty package skeleton"
    - "add CONTRACT.md files"
    - "update VERSION.json required_roots/install_allow_roots/smoke_imports"
    - "update manager allowlist to install book_pipeline_core/**"
    - "add import smoke tests"
    - "add architecture documentation"
  forbidden_changes:
    - "do not move Section 3 behavior yet"
    - "do not rewrite upload queue adoption"
    - "do not rewrite final assembly"
    - "do not merge Section 4 image classification"
```

Patch 1 success condition:

```text
A new package root can exist, be installed by manager, imported by tests, and survive smoke tests.
No functional behavior is changed.
```

---

# 3. Architecture Step 2 patch boundary

After Step 1 succeeds:

```yaml
architecture_patch_2:
  goal: "extract boring shared helpers"
  candidate_modules:
    - "book_pipeline_core/shared/csv_io.py"
    - "book_pipeline_core/shared/json_io.py"
    - "book_pipeline_core/shared/naming.py"
    - "book_pipeline_core/shared/paths.py"
    - "book_pipeline_core/shared/report_policy.py"
  compatibility_rule:
    - "book_pipeline.py keeps wrapper functions with old names"
    - "existing tests still import book_pipeline as bp"
```

No Section 3 feature changes yet.

---

# 4. Architecture Step 3 patch boundary

Only after Steps 1–2:

```yaml
architecture_patch_3:
  goal: "extract Section 3 pure helpers"
  candidate_modules:
    - "section3_conversion_exchange/chunk_identity.py"
    - "section3_conversion_exchange/api_orchestration.py"
    - "section3_conversion_exchange/recovery_classes.py"
    - "section3_conversion_exchange/reports.py"
  allowed_behavior_change:
    - "none unless tests explicitly pin old behavior and architect approves correction"
```

This is when Section 3 can begin carrying its own weight.

---

# 5. Re-entry checklist for any future patch

```yaml
patch_reentry:
  first_question:
    - "Which section owns this?"
  second_question:
    - "Which artifacts does it write?"
  third_question:
    - "Which other sections read those artifacts?"
  fourth_question:
    - "Is this shared mechanic or section meaning?"
  fifth_question:
    - "Does manager install every new importable file?"
  sixth_question:
    - "Can a future assistant re-enter this patch without loading the whole app?"
```

If any answer is unclear, write or update a map before coding.

---

# 6. Proposed immediate work item

Create a no-feature architecture patch with:

```text
book_pipeline_core/
  __init__.py
  CONTRACT.md
  shared/
    __init__.py
    CONTRACT.md
  sections/
    __init__.py
    CONTRACT.md
    section1_intake/
      __init__.py
      CONTRACT.md
    section2_structure/
      __init__.py
      CONTRACT.md
    section3_conversion_exchange/
      __init__.py
      CONTRACT.md
    section4_review/
      __init__.py
      CONTRACT.md
    section5_assembly/
      __init__.py
      CONTRACT.md
    section6_storage/
      __init__.py
      CONTRACT.md
  cli/
    __init__.py
    CONTRACT.md
  ui/
    __init__.py
    CONTRACT.md
```

Do not move behavior yet.

This patch exists only to prove:

```text
package root exists
manager installs it
import tests pass
future modularization will not repeat the section3_api_orchestration.py failure
```

---

# 7. Architect review questions

```yaml
questions_for_architect:
  - "Are Section 3 boundaries correct as conversion_exchange rather than mineru_api?"
  - "Should page_range_handle be global shared parsing but Section 3 identity issuance?"
  - "Is the mutation-rights table too strict or not strict enough?"
  - "Should manager support required_roots/install_allow_roots/smoke_imports in VERSION.json?"
  - "Should shared/report_policy own no-duplication rules globally?"
  - "What is the safest order for extracting shared helpers without destabilizing old tests?"
  - "Should Section 3 pure helpers be extracted before or after UI panel extraction?"
  - "What import direction rule should be enforced by tests?"
```

---

# 8. Final return

```yaml
final_return:
  proceed_now:
    - "Use these two maps as Architecture Step 0."
    - "Do not feature-patch until manager/package skeleton is accepted."
  first_patch_after_this:
    - "Architecture Patch 1: package skeleton + manager install contract + import smoke tests."
  mental_offload_rule:
    - "Every extracted section must have a CONTRACT.md that tells future developers what they can ignore."
```
