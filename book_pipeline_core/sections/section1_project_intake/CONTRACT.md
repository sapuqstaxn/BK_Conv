# Section 1 Project Intake Contract — Detached Slice

Status: `detached_parallel_slice`  
Capsule: `section1-project-intake-detached-v2`  
Reserved target: `book_pipeline_core/sections/section1_project_intake/`

Section 1 is developed outside the installed update sequence. This capsule does
not edit `book_pipeline.py`, does not provide a root `VERSION.json`, and must
not be installed through the current update manager.

## Core principle

```text
Section 1 establishes durable local identity and source provenance.
Later sections interpret, convert, repair, assemble, classify, and deposit.
```

## Section 1 owns

- initial conversion-project creation
- initial shared-directory materialization
- identity bootstrap for `project_id`, `book_id`, `short_name`, and title
- controlled single-source PDF registration
- `00_source_pdf/source.pdf`
- flat `01_plan/book_manifest.yaml` compatibility persistence
- workspace `projects.csv` compatibility persistence
- source-PDF resolution for downstream readers
- read-only SHA-256 source fingerprinting
- read-only exact-duplicate reporting across registered workspace projects
- read-only discovery of candidate multi-file source materials
- read-only candidate ordering previews

## Section 1 does not own

- semantic chapter, week, lecture, or sheet interpretation
- final source-material manifest schema
- authoritative assembly order
- physical conversion partitioning
- upload queue identity
- MinerU return exchange
- normalization or evidence packaging
- OCR correction
- library classification ontology
- library deposit policy
- duplicate reuse, skip, or blocking policy
- global fingerprint indexing or cache persistence
- global storage migration or cleanup

## Stable existing Python dock

```python
from book_pipeline_core.sections.section1_project_intake import (
    ExactDuplicateReport,
    FileSystemSection1Dock,
    Section1ProjectIntakePort,
    SourceFingerprint,
)
```

`Section1ProjectIntakePort` is unchanged from detached capsule v1.

## Additive multi-file dock

```python
from book_pipeline_core.sections.section1_project_intake import (
    FileSystemSection1MultiFileDock,
    Section1MultiFileDiscoveryPort,
    SourceMaterialDiscoveryReport,
    SourceOrderMode,
    SourceOrderPreview,
)
```

The multi-file capability is an optional additive port. Existing consumers do
not need to implement it or change imports.

## Artifact and report docks

```text
S1.OUT.project_identity
S1.OUT.project_root
S1.OUT.source_pdf
S1.OUT.book_manifest
S1.OUT.workspace_registry
S1.OUT.initial_layout
S1.OUT.source_fingerprint
S1.OUT.exact_duplicate_report
S1.OUT.source_material_discovery
S1.OUT.source_order_preview
```

All v1 docks preserve their previous meaning and signatures.

## Incoming policy and adapter docks

```text
S1.IN.name_sanitizer
S1.IN.identity_policy
S1.IN.storage_layout_policy
S1.IN.clock
S1.IN.duplicate_decision_policy
S1.IN.page_counter
S1.IN.source_order_policy
```

`S1.IN.page_counter` is an adapter, not a persisted authority. The default
implementation tries `pypdf`, then PyMuPDF, and records a non-fatal issue when
page count cannot be read.

`S1.IN.source_order_policy` is reserved. Section 1 currently previews orders but
does not select the authoritative order.

## Exact-duplicate contract

```text
candidate source
→ calculate SHA-256
→ read registered projects from workspace projects.csv
→ resolve each registered source
→ compare file size
→ hash only equal-size sources
→ return exact matches and non-fatal scan issues
```

The scan does not write a manifest field, cache, index, or report file.

## Multi-file discovery contract

```text
directory or caller-selected files
→ capture source_ref, filename, suffix, size, discovery index
→ count pages through an injected/best-effort adapter
→ optionally calculate an in-memory fingerprint
→ return immutable source-material facts and non-fatal issues
```

Supported order previews:

```text
discovery:
  caller selection or filesystem enumeration order
  non-portable and never silently promoted to authority

name:
  deterministic case-insensitive lexical source_ref order

windows_natural:
  deterministic Windows-like numeric filename order
  not a claim of exact Explorer locale behavior

csv:
  read-only ingress adapter
  accepts common legacy path/name and order column aliases
  does not define or write the future shared manifest schema
```

`SourceOrderPreview.rows()` adds provisional merged-page coordinates. Once one
material has an unknown page count, later merged coordinates remain unknown
rather than presenting false precision.

## Legacy compatibility

The following remain unchanged:

- `Section1ProjectIntakePort`
- `FileSystemSection1Dock`
- `integration/legacy_binding_map.json`
- flat manifest behavior
- single-source registration behavior
- project-id fallback characterization

A legacy caller that only needs paths may use:

```python
paths = ordered_paths(order_preview)
```

No existing consumer migration or dock sign-out is required. See
`integration/section1_protocol_compatibility.json`.

## Cross-section boundary

```text
Section 1:
  records source facts and presents candidate orders

Section 2:
  proposes semantic structure and chapter/week relations

user or approved policy:
  chooses or edits the authoritative order

Section 5:
  applies the approved assembly order
```

## Extension handles

```text
S1-XP-001:
  library classification and use
  status: deferred

S1-XP-002:
  exact duplicate source detection
  status: implemented as detached read-only dock

S1-XP-003:
  multi-file source-material intake
  status: read-only discovery and order preview implemented
  remaining gate: shared manifest and authoritative-order protocol
```

## Discussion-required gates

Do not cross these boundaries without a coordinated decision:

1. persist `source_sha256` in a shared artifact or index;
2. make duplicate matches block, reuse, or redirect conversion;
3. expand duplicate discovery to a library-wide authority;
4. freeze or write `01_plan/source_material_manifest.csv`;
5. choose one automatic order as authoritative;
6. let Section 2 or Section 5 mutate Section 1 source facts;
7. resolve the final authority relationship between `project_id` and `book_id`.

## Reattachment gate

The slice may be wired into the application only when:

1. all actively modularized sections have frozen dock manifests;
2. one integration base has been selected;
3. the global version is advanced once for the combined integration;
4. compatibility wrappers are changed in one coordinated patch;
5. cross-section bridge tests pass;
6. the update manager receives one linear integration overlay.

## Composition-injection consequence — v2.1

The six composed compatibility helpers remain Section 1 responsibilities:

```text
read_project_registry
write_project_registry
parse_simple_manifest
write_manifest_data
update_manifest_fields
ensure_minimal_manifest
```

The live module may retain legacy-signature wrappers, but those wrappers
delegate and inject the application's current path, read/write, ensure, and
update seams. The revision is additive: new collaborator arguments are
keyword-only, standalone filesystem defaults remain available, and no registry
path, manifest path, identity policy, storage schema, or cross-section protocol
is defined by this consequence. `Section1ProjectIntakePort` and
`FileSystemSection1Dock` remain unchanged.
