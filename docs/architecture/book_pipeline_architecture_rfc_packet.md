# Architecture RFC Packet — Book Pipeline Modularization and Mental-Offload Refactor

Status: Draft for software-architect review  
Prepared for: Book Pipeline / App Update Manager development line  
Current observed line: `3.4.8.8` → attempted `3.4.8.9-pre.1`  
Primary purpose: decide the future development structure before more feature patches  
Decision needed: approve, modify, or reject the proposed modularization strategy before implementing the next patch

---

## 0. Executive summary

Book Pipeline has reached the point where the current monolithic `book_pipeline.py` structure slows development and increases integration risk. The most recent failure was not caused by Section 3 logic itself. It happened because `book_pipeline.py` imported a newly extracted helper module, but the App Update Manager did not install that module. That exposed a larger architectural contradiction: the code began modularizing before the install/update contract and development structure were ready.

The larger pain is not only packaging. Developers and future assistants now spend too much time re-orienting across unrelated concerns. A small Section 3 change requires re-reading or mentally loading a large app surface that includes intake, chapter planning, upload queues, MinerU API transport, evidence normalization, storage migration, assembly, OCR fixes, image review, Streamlit UI, CLI parsing, report schemas, and manager behavior. This makes parallel development and local correction difficult.

This RFC proposes a structure-first pass before the next feature patch. The goal is to make correction and re-entry cheaper than rebuilding context.

The recommended direction is a strangler-style refactor:

```text
book_pipeline.py = backwards-compatible CLI shim
book_pipeline_core/ = real package
book_pipeline_core/shared/ = stable low-level helpers
book_pipeline_core/sections/<section>/ = section-owned logic
book_pipeline_core/cli/ = parser and dispatch
book_pipeline_core/ui/ = Streamlit panel adapters
manager allowlist = must install package directories
smoke tests = must import package before install is accepted
```

The first architecture patch should not move major behavior. It should establish the package skeleton, install contract, import smoke tests, and section-boundary rules. Only after that should we extract Section 3.

---

## 1. Stem pressure — why this architecture work is forced

### 1.1 Observed failure

A pre-3.4.8.9 patch attempted to modularize Section 3 API orchestration by adding:

```text
section3_api_orchestration.py
```

But the App Update Manager’s allowlist did not install that file. `book_pipeline.py` then failed on import:

```text
ModuleNotFoundError: No module named 'section3_api_orchestration'
```

The installer allowed known top-level files, tests, README files, and `VERSION.json`, but the install contract did not yet know that new app modules were valid patch artifacts.

This is not just a missing-file bug. It is a system-boundary bug.

### 1.2 Deeper development failure

The current monolith causes repeated orientation overhead:

```text
small local change
→ must understand whole file
→ must avoid unrelated regressions
→ must scan old assumptions
→ must update UI/CLI/report/test surfaces manually
→ must remember manager install behavior
```

This is exactly the pattern the user described: sometimes 10 minutes of orientation are needed before making a small change. The code shape forces developers to constantly reload too much context.

### 1.3 Principal contradiction

Future development needs stable local modules so that a developer can work inside one section without mentally loading the whole application.

But modularization itself becomes dangerous if the installer, test strategy, import contract, and section boundaries are not designed first.

So the principal contradiction is:

```text
We need modularization to reduce cognitive load,
but premature modularization without install/test contracts creates new failure modes.
```

---

## 2. Goals

### 2.1 Development goals

1. Let each section be modified locally without reasoning about the entire app.
2. Reduce re-orientation time for future assistants and developers.
3. Make section ownership explicit.
4. Support parallel development across sections.
5. Preserve current CLI behavior while moving internals gradually.
6. Keep patches small and reviewable.
7. Make new modules installable by manager contract.
8. Make import failures visible before a patch is accepted.

### 2.2 Operational goals

1. Keep existing project folders compatible.
2. Keep old CLI commands working during migration.
3. Keep Streamlit app functional during migration.
4. Preserve report names and schema versions unless intentionally migrated.
5. Avoid broad storage/report cleanup during architecture work.

### 2.3 Assistant re-entry goals

1. A future assistant should know where to look for a Section 3 issue without scanning Section 2/5/6.
2. A future assistant should be able to inspect the section README and tests before touching code.
3. A future assistant should see lifecycle status: active, provisional, superseded, deprecated.
4. Patches should declare touched sections and allowed shared dependencies.

---

## 3. Non-goals

This architecture RFC does not propose:

1. No rewrite of the full pipeline.
2. No legacy upload queue adoption yet.
3. No Section 4 image classification merge.
4. No final assembly rewrite.
5. No broad storage deletion.
6. No new database/GraphRAG infrastructure yet.
7. No immediate full plugin architecture unless the architect recommends it.
8. No breaking CLI command names.

---

## 4. Current architecture problem map

Current effective responsibilities in `book_pipeline.py` include:

```text
project creation
PDF inspection
chapter plan/source selection
upload queue splitting
Section 3 upload partitioning
MinerU API token handling
MinerU API submit/poll/fetch/refetch/retry
return detection and normalization
evidence layout adoption
storage cleanup
image audit
OCR fixes
assembly
regex/handle insertion
assistant packet export
CLI parser
shared IO helpers
report schema constants
```

This makes `book_pipeline.py` an overloaded “god file.” Any new work risks violating hidden assumptions from another area.

Current Streamlit app issues:

```text
UI builds command lists inline
advanced controls appear in the local visual path of basic actions
Section 3 controls mix token setup, upload, retry, refetch, normalization, and report opening
button semantics depend on global local variables
```

Current manager issue:

```text
manager install allowlist knows historical file shapes
manager does not yet understand package directories as app-owned modules
py_compile does not catch missing imports
required_files in VERSION.json is not enough if installer allowlist blocks new files
```

---

## 5. Design principles

### 5.1 Thin entrypoint principle

`book_pipeline.py` should become a compatibility shell.

It should eventually contain:

```text
import stable package
build parser
dispatch command
preserve old command names
minimal compatibility wrappers
```

It should not contain Section 3 algorithms or large report builders.

### 5.2 Section-local ownership principle

Each section should own:

```text
models.py
commands.py
reports.py
tests/
README.md or CONTRACT.md
```

A Section 3 patch should mostly touch:

```text
book_pipeline_core/sections/section3_mineru/**
tests/section3/**
```

It should not require modifying assembly, image review, or Section 2 internals.

### 5.3 Shared kernel discipline

Shared helpers are allowed but must be boring:

```text
csv_io
json_io
path resolution
time/version helpers
safe names
file size/hash
report registry
```

Shared code should not contain section policy.

### 5.4 Dependency direction

Allowed:

```text
section module → shared helpers
CLI → section commands
UI panel → CLI command builder or section UI adapter
tests → public section commands/models
```

Avoid:

```text
shared helpers → section modules
section2 internals → section3 internals
section3 internals → section5 internals
UI → deep private helpers
manager → app internals
```

### 5.5 Install contract first

A new module is not real until:

```text
it is included in the ZIP
VERSION.json required_files or package contract names it
manager allowlist accepts it
import smoke test imports it
unit tests run from installed repo
```

### 5.6 Mental-offload principle

A developer should be able to start work from one bounded entry:

```text
section README
section commands.py
section tests
section report schemas
```

They should not need to mentally load unrelated sections.

### 5.7 Flexible movement cell principle

Borrowed from the uploaded TCYMO method: do not freeze the whole app into a rigid template too early. The architecture should preserve movement and future re-entry.

Each section should have a small “movement cell”:

```text
stem: why this section exists and what pressure it answers
branch: public commands, models, reports, dependencies, false friends
return: current status, open contradictions, next safe patch route
```

This gives future assistants enough context without requiring a whole-project reload.

---

## 6. Proposed target package structure

Strawman, not final commitment:

```text
book_pipeline.py
book_pipeline_milestone3_4_pipeline_app.py
launcher.py
VERSION.json
README*.md

book_pipeline_core/
  __init__.py
  version.py
  project_context.py

  shared/
    __init__.py
    csv_io.py
    json_io.py
    paths.py
    naming.py
    pdf_utils.py
    reports.py
    schema.py
    time_utils.py

  cli/
    __init__.py
    parser.py
    dispatch.py
    compatibility.py

  ui/
    __init__.py
    app_shell.py
    section1_panel.py
    section2_panel.py
    section3_panel.py
    section5_panel.py
    reports_panel.py

  sections/
    __init__.py

    section1_intake/
      __init__.py
      commands.py
      models.py
      reports.py
      CONTRACT.md

    section2_structure/
      __init__.py
      commands.py
      chapter_plan.py
      source_selection.py
      models.py
      reports.py
      CONTRACT.md

    section3_mineru/
      __init__.py
      commands.py
      upload_partitions.py
      api_tokens.py
      api_orchestration.py
      api_submit.py
      api_poll.py
      api_fetch.py
      return_status.py
      return_ingestion.py
      legacy_adoption.py
      models.py
      reports.py
      CONTRACT.md

    section4_review/
      __init__.py
      commands.py
      models.py
      reports.py
      CONTRACT.md

    section5_assembly/
      __init__.py
      commands.py
      assembly_order.py
      assemble.py
      regex_handles.py
      models.py
      reports.py
      CONTRACT.md

    section6_storage/
      __init__.py
      commands.py
      evidence_layout.py
      cleanup.py
      migration.py
      models.py
      reports.py
      CONTRACT.md
```

---

## 7. Section ownership proposal

### 7.1 Section 1 — Intake

Owns:

```text
project initialization
source PDF registration
workspace registry
minimal project structure
```

Does not own:

```text
chapter planning
upload chunks
MinerU API
final assembly
```

### 7.2 Section 2 — Book structure

Owns:

```text
semantic book model
outline/TOC/chapter plan
selected chapter/source planning
front/back/index/notation awareness
future assembly guidance
```

Does not own:

```text
physical MinerU upload PDF chunks
API batching
return download
evidence storage migration
```

### 7.3 Section 3 — MinerU exchange

Owns:

```text
physical upload partitions
02_upload_queue as compatibility physical storage
MinerU token pool
API planning
API submit/poll/fetch/refetch
manual/client/API return ingestion
artifact validation
page coverage
recovery classes
legacy upload adoption
normalization into active evidence package
```

Does not own:

```text
semantic chapter model
final book assembly
image semantic review
storage cleanup policy beyond Section 3 evidence package contracts
```

### 7.4 Section 4 — Review/image layer

Owns:

```text
image review prototype
future image classification
math crop/diagram/QED decisions
```

Does not own:

```text
MinerU API transport
legacy upload adoption
final assembly rewrite
```

### 7.5 Section 5 — Assembly

Owns:

```text
assembly order
book-level Markdown
regex/handle layer on assembled output
line maps
```

Does not own:

```text
API return fetching
physical upload partitions
source PDF intake
```

### 7.6 Section 6 — Storage/report/migration

Owns:

```text
storage layout
migration discipline
cleanup reports
stale derived report handling
no-duplication reporting principle
```

Does not own:

```text
Section 3 task state
Section 2 book semantics
Section 5 assembly order
```

### 7.7 Section 7 — App Update Manager

External app.

Owns:

```text
patch install
allowlist
version history
assistant packets
manager UI
managed app smoke tests
```

Does not belong inside `book_pipeline_core`.

---

## 8. Public interfaces

Each section exposes only public functions through `commands.py`.

Example:

```python
# allowed
from book_pipeline_core.sections.section3_mineru.commands import run_api_plan

# discouraged
from book_pipeline_core.sections.section3_mineru.api_fetch import _find_zip_shape
```

Public section command shape:

```python
def command_name(args: argparse.Namespace) -> None:
    ...
```

Internal pure functions may live in submodules, but tests should prefer public command or public model functions unless testing an isolated algorithm.

---

## 9. CLI dispatch proposal

Short-term:

```text
book_pipeline.py keeps parser
commands delegate to book_pipeline_core
```

Medium-term:

```text
book_pipeline_core/cli/parser.py owns parser registration
each section exports register_commands(subparsers)
book_pipeline.py imports and calls build_parser()
```

Example strawman:

```python
# book_pipeline.py
from book_pipeline_core.cli.parser import build_parser

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)

if __name__ == "__main__":
    main()
```

Section command registration:

```python
# book_pipeline_core/sections/section3_mineru/commands.py
def register_commands(subparsers):
    p = subparsers.add_parser("section3-api-plan")
    ...
    p.set_defaults(func=command_section3_api_plan)
```

Potential architect question:

```text
Should CLI registration be centralized for discoverability,
or section-local for modular ownership?
```

---

## 10. Streamlit UI architecture proposal

Current problem:

```text
book_pipeline_milestone3_4_pipeline_app.py is a long UI file that builds command arrays inline
```

Target:

```text
Streamlit app shell owns workspace/project selection and tabs.
Each panel module renders one section.
Panel modules call command builders, not deep internals.
```

Possible structure:

```text
book_pipeline_core/ui/app_shell.py
book_pipeline_core/ui/section2_panel.py
book_pipeline_core/ui/section3_panel.py
book_pipeline_core/ui/reports_panel.py
```

UI rule:

```text
UI panel may read CSV reports.
UI panel may build CLI commands.
UI panel should not implement business logic.
```

---

## 11. Manager install/update contract

### 11.1 Current failure mode

Manager allowed patch file list omitted the new module. The installer copied known files and then smoke tests failed on import.

### 11.2 Required manager contract

Manager should allow:

```text
book_pipeline.py
book_pipeline_milestone3_4_pipeline_app.py
launcher.py
VERSION.json
README*.md
tests/**
book_pipeline_core/**
```

Potentially also during transition:

```text
section3_api_orchestration.py
```

But the long-term answer should be package-directory installation, not arbitrary top-level module sprawl.

### 11.3 Required pre-install validation

Manager should verify:

```text
1. All VERSION.json.required_files exist in ZIP.
2. Every required file is allowed by install policy.
3. Package directories named in install policy are copied.
4. No blocked runtime folders are included.
5. Import smoke test passes in a staged temp repo before overwriting live repo, if feasible.
```

### 11.4 Required smoke tests

At minimum:

```powershell
python -c "import book_pipeline"
python -c "import book_pipeline_core"
python -m py_compile book_pipeline.py book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

Important correction:

```text
py_compile alone is not sufficient.
It validates syntax but does not catch missing runtime imports.
```

---

## 12. Report and schema versioning

Current report schema constants are scattered across the monolith.

Target:

```text
shared/schema.py = stable cross-section helpers only
sectionX/reports.py = section-specific field lists and schema versions
```

Rules:

1. Report fields live with the owning section.
2. Shared report registry helpers live in shared.
3. Schema version bump must be local to owning report.
4. Cross-section reports must declare owner and dependency.
5. Deprecated report aliases should be marked, not silently removed.

---

## 13. Testing strategy

### 13.1 Test directory shape

Short term:

```text
tests/
  test_import_smoke.py
  test_manager_install_contract.py
  test_section3_*.py
```

Long term:

```text
tests/
  shared/
  section1/
  section2/
  section3/
  section5/
  section6/
  integration/
```

### 13.2 Required test classes

Import smoke:

```python
def test_import_book_pipeline():
    import book_pipeline

def test_import_core_package():
    import book_pipeline_core
```

Manager contract:

```python
def test_version_required_files_exist_in_patch_zip():
    ...

def test_manager_allowlist_accepts_book_pipeline_core():
    ...
```

Section-local regression:

```text
Section 3 tests should not import Section 5 internals.
Section 5 tests should not import Section 3 internals.
```

Integration tests should be explicit and rare.

---

## 14. Migration strategy

### Phase 0 — Manager/install contract repair

Purpose: make modularization installable.

Changes:

```text
manager allowlist allows book_pipeline_core/**
manager or app validation imports book_pipeline and book_pipeline_core
VERSION required_files can include package directories or manifest
```

No feature changes.

Exit criteria:

```text
empty book_pipeline_core package installs
python -c "import book_pipeline"
python -c "import book_pipeline_core"
tests pass
```

### Phase 1 — Package skeleton

Purpose: make section homes without moving behavior.

Changes:

```text
book_pipeline_core/
book_pipeline_core/shared/
book_pipeline_core/sections/
CONTRACT.md files
no algorithm migration yet
```

Exit criteria:

```text
package imports
manager installs package
no behavior changes
```

### Phase 2 — Shared helper extraction

Move boring helpers first:

```text
read_csv/write_csv
read_json/write_json
safe path helpers
sanitize/natural_key
file stats/hash
pipeline version
report registry shell
```

Keep wrappers in `book_pipeline.py` to avoid breakage.

Exit criteria:

```text
old imports still work
tests pass
diff mostly mechanical
```

### Phase 3 — Section 3 extraction

Move Section 3 into:

```text
book_pipeline_core/sections/section3_mineru/
```

Suggested order:

```text
models.py
reports.py
api_tokens.py
api_orchestration.py
upload_partitions.py
api_fetch.py
return_status.py
legacy_adoption.py
commands.py
```

Exit criteria:

```text
Section 3 commands delegate
old CLI commands remain stable
Section 3 tests pass
no Section 5/Section 4 changes
```

### Phase 4 — UI panel extraction

Move Section 3 UI into:

```text
book_pipeline_core/ui/section3_panel.py
```

Exit criteria:

```text
Streamlit app shell imports panel
UI command builders testable separately
```

### Phase 5 — Remaining sections

Order proposal:

```text
Section 6 storage/migration
Section 2 book structure
Section 5 assembly
Section 1 intake
Section 4 review last
```

Rationale:

```text
Section 3 and Section 6 currently carry most compatibility and recovery risk.
Section 4 is still evolving separately and should not be forced too early.
```

---

## 15. Patch discipline after architecture pass

Every patch should declare:

```text
Patch name:
Touched sections:
Shared modules touched:
CLI commands changed:
UI panels changed:
Reports changed:
Migration needed:
Backward compatibility:
Tests:
Known non-goals:
```

Example:

```text
Patch: 3.4.8.9_section3_legacy_upload_queue_adoption
Touched sections: section3_mineru only
Shared modules: none
Reports: section3_legacy_upload_queue_audit.csv, adoption_plan.csv, conflicts.csv
Non-goals: Section 4, final assembly, broad cleanup, manager changes
```

---

## 16. TCYMO-style movement cells for architecture docs

Each section should include a compact `CONTRACT.md` using this shape:

```text
Stem:
  Why this section exists.
  What contradiction it owns.
  What future assistant should re-enter for.

Branch:
  Public commands.
  Public reports.
  Internal modules.
  Dependencies.
  False friends.
  Do-not-own list.

Return:
  Current lifecycle status.
  Open contradictions.
  Next safe patch route.
  Tests that prove the section boundary.
```

This is not ceremony for ceremony’s sake. It answers the real development pain: future assistants should be able to re-enter locally.

Anti-drift tests:

```text
Does this section document help a future assistant work locally?
Can a small branch item be edited without rewriting the whole node?
Does new infrastructure reduce orientation, or add bureaucracy?
```

---

## 17. Architecture options

### Option A — Keep top-level helper modules

Example:

```text
section3_api_orchestration.py
section3_legacy_adoption.py
```

Pros:

```text
simple
minimal path changes
quick repair
```

Cons:

```text
top-level sprawl
manager allowlist needs repeated updates
weak section boundaries
harder future package organization
```

Assessment: acceptable as emergency repair only.

### Option B — Package by section under `book_pipeline_core`

Pros:

```text
clear ownership
manager allowlist can include one package directory
works with current CLI
supports gradual extraction
mental offload improves
```

Cons:

```text
requires initial architecture patch
requires import discipline
requires manager contract update
```

Assessment: recommended.

### Option C — Full plugin system

Pros:

```text
strong modularity
sections can self-register commands
future extension-friendly
```

Cons:

```text
too much infrastructure now
could create new cognitive burden
not forced yet
```

Assessment: maybe later, not now.

### Option D — Full rewrite

Pros:

```text
clean slate
```

Cons:

```text
high risk
breaks compatibility
delays current goals
large test burden
```

Assessment: reject.

---

## 18. Recommended decision

Proceed with Option B:

```text
book_pipeline_core package
section-owned modules
manager package allowlist
import smoke tests
strangler migration
```

Do not implement more feature patches until Phase 0 and Phase 1 are done.

Recommended next patch:

```text
book_pipeline_milestone3_4_8_9_architecture_1_package_contract_patch.zip
```

Scope:

```text
manager install contract
empty package skeleton
import smoke tests
CONTRACT.md section docs
no feature behavior changes
```

---

## 19. Risks and mitigations

### Risk: package extraction causes circular imports

Mitigation:

```text
shared helpers cannot import sections
sections expose public commands only
compatibility wrappers live at edges
```

### Risk: too many tiny modules increase orientation cost

Mitigation:

```text
one section CONTRACT.md
one commands.py per section
do not split before repeated use forces it
```

### Risk: manager installs too much

Mitigation:

```text
allow book_pipeline_core/**
block caches, archives, runtime outputs, tokens
validate patch contents
```

### Risk: tests become slow or broad

Mitigation:

```text
section-local tests by default
integration tests explicit
import smoke always cheap
```

### Risk: old `book_pipeline.py` wrappers drift from new modules

Mitigation:

```text
wrappers call section commands only
no duplicate logic in wrappers
deprecation comments
```

---

## 20. Questions for software architect

1. Are the section boundaries correct?
2. Should code be organized by section, by technical layer, or a hybrid?
3. Should CLI command registration be centralized or section-local?
4. Should `book_pipeline.py` remain the only public CLI entrypoint?
5. Should `VERSION.json.required_files` allow directories like `book_pipeline_core/**`?
6. What is the safest manager allowlist policy for package directories?
7. How should we avoid circular imports while preserving convenient wrappers?
8. Should report schemas live section-local or in one registry?
9. What migration order best reduces risk?
10. Are `CONTRACT.md` movement cells useful or too much process?
11. Should UI panels call CLI command builders or direct section functions?
12. What additional smoke tests would catch install/import drift?
13. Is a plugin architecture premature?
14. What part of the proposed plan is over-engineered?
15. What hidden coupling are we missing?

---

## 21. Architect prompt

```text
We are maintaining a Python/Streamlit app called Book Pipeline. The current app is a large monolithic script, book_pipeline.py, with many sections: intake, book structure, MinerU API exchange, storage/migration, assembly, and review.

A recent attempt to modularize Section 3 failed during manager install: book_pipeline.py imported a new module, but the App Update Manager allowlist did not install that module. This revealed that our code architecture and installer contract are not aligned.

The larger problem is cognitive load: even a small local change can require long re-orientation across the whole monolith. We want a structure that lets future developers and assistants mentally offload unrelated sections and work locally.

Please critique and improve this proposed refactor:

- Keep book_pipeline.py as a backwards-compatible CLI shim.
- Move real logic into book_pipeline_core/.
- Use section-local packages under book_pipeline_core/sections/.
- Keep shared IO/path/report helpers under book_pipeline_core/shared/.
- Update manager allowlist to install book_pipeline_core/**.
- Add import smoke tests before install is accepted.
- Migrate behavior gradually, starting with manager/package contract, then shared helpers, then Section 3.
- Use section CONTRACT.md files to preserve purpose, public commands, dependencies, false friends, lifecycle status, and next safe patch routes.

Please focus on:
1. package boundaries,
2. dependency direction,
3. avoiding circular imports,
4. CLI dispatch design,
5. Streamlit UI panel design,
6. manager/install contract,
7. report/schema versioning,
8. test strategy,
9. safe migration order,
10. risks we are missing,
11. ways to reduce cognitive load without over-engineering.
```

---

## 22. Proposed acceptance criteria for architecture review

The architect’s response should help decide:

```text
approved package shape
approved manager allowlist policy
approved command dispatch strategy
approved first architecture patch scope
approved migration order
explicit rejected options
explicit risks and mitigations
```

No feature patch should proceed until these decisions are recorded.

---

## 23. Immediate next step after architect review

If the architect approves the general direction:

```text
Build architecture patch 1:
- manager allowlist accepts book_pipeline_core/**
- add empty book_pipeline_core package
- add CONTRACT.md files
- add import smoke tests
- keep all existing behavior unchanged
```

Then test:

```powershell
python -c "import book_pipeline"
python -c "import book_pipeline_core"
python -m py_compile book_pipeline.py book_pipeline_milestone3_4_pipeline_app.py
python -m unittest discover -s tests -v
```

Only after that:

```text
Start extracting Section 3.
```
