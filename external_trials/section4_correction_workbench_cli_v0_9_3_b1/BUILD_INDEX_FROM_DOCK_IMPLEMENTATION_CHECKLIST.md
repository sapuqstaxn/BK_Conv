# `build-index-from-dock` Implementation Checklist

## Status

```yaml
implementation_readiness: "ready"
scope: "single indexing-enabled evidence unit"
legacy_build_index_changed: false
production_evidence_role_default_selected: false
```

## 1. Frozen scope

- [ ] Add a separate `build-index-from-dock` CLI command.
- [ ] Leave legacy `build-index` parser, scanner, output, and tests unchanged.
- [ ] Support exactly one indexing-enabled evidence unit in v1.
- [ ] Do not stage a fake `04_normalized_mineru` directory.
- [ ] Do not refactor the monolith.
- [ ] Do not normalize, copy, rename, repair, or mutate Section 3 inputs.
- [ ] Do not add PDF rendering, semantic trust, issue detection, or patch behavior.
- [ ] Do not define a global production default for which Section 3 evidence JSON role is indexed.

## 2. Exact identity field shape

Use the current dock-required `unit_id` only as a Section-4-local compatibility identity.

```yaml
evidence_units:
  - unit_id: "s4dock-unit-<deterministic-handle>"
    unit_id_semantics: "section4_input_dock_local"

    chunk_id: "authoritative-section3-chunk-id"

    evidence_unit_id: "authoritative-section3-chunk-id"
    evidence_unit_id_basis:
      relation: "alias_of"
      source_field: "chunk_id"
      compatibility_version: "v0"

    section3_unit_id: null
    # Optional broader chapter/unit identity from Section 3.
    # It is not equivalent to chunk_id or evidence_unit_id.

    document_id: ""
    revision_id: ""
    conversion_run_id: null
```

Rules:

- [ ] `chunk_id` is required and preserved unchanged.
- [ ] `evidence_unit_id` is required.
- [ ] For v1, require `evidence_unit_id == chunk_id`.
- [ ] Require the explicit alias basis shown above.
- [ ] `section3_unit_id` is optional and preserved as opaque upstream provenance.
- [ ] `unit_id` must be labelled `section4_input_dock_local`.
- [ ] Never expose dock `unit_id` as though it were the legacy Section 3 `unit_id`.
- [ ] Existing generated conversion-index row `unit_id` remains unchanged.
- [ ] Add `evidence_unit_id` and `chunk_id` provenance fields to dock-built index rows.

## 3. Nullable conversion-run contract

- [ ] `conversion_run_id` means an upstream Section 3 execution only.
- [ ] Accept `null`; normalize empty string to `null`.
- [ ] Do not invent a canonical conversion-run ID.
- [ ] Require explicit `revision_id`.
- [ ] Require verified source identity and artifact hashes.
- [ ] Require deterministic `index_input_sha256`.
- [ ] Preserve the blank upstream run value in the normalized receipt.
- [ ] Do not emit an adapter-derived run ID as upstream identity.
- [ ] If an internal compatibility value becomes unavoidable, keep it private and clearly labelled.

## 4. Indexing extension schema

Add a strict, versioned `indexing` block:

```yaml
indexing:
  schema_version: "section4.index_input.v1"
  canonicalization_version: "section4.index_input.c14n.v1"
  index_input_sha256: ""

  page_mapping:
    mode: "contiguous"
    source_page_start: 46
    source_page_end: 71
    source_page_base: 1
    evidence_page_index_base: 0
    source_pdf_mode: "book"

  coordinate_declarations:
    mineru_bbox_space: null
    pdf_bbox_space: "pdf_points"
    page_index_base: 0
    source_pdf_page_base: 1

  evidence_json:
    - role: "content_list"
      path: ""
      sha256: ""
      sha256_custody: "adapter_computed | upstream_supplied"
      upstream_fingerprint: null
      schema_version: ""
      include_in_index: true

  extensions: {}
```

Validation:

- [ ] Strictly validate known fields inside `indexing`.
- [ ] Reject unknown indexing fields outside `extensions`.
- [ ] Reject unsupported evidence roles.
- [ ] Reject duplicate/conflicting role declarations.
- [ ] Require exactly one or more explicitly `include_in_index: true` entries for JSON indexing.
- [ ] Do not infer evidence role from filename.
- [ ] Coordinate values such as MinerU bbox space must remain nullable/`unknown` unless proven.
- [ ] Coordinate-dependent operations fail closed when the relation is unknown.

## 5. Page mapping

For v1:

- [ ] Support `mode: contiguous`.
- [ ] Require explicit one-based `source_page_start` and `source_page_end`.
- [ ] Require explicit index bases.
- [ ] Require `source_pdf_mode: book | chunk`.
- [ ] Reject range length incompatible with indexed evidence pages.
- [ ] Never parse the source range from `chunk_id`.
- [ ] Reject non-contiguous/reordered/multi-PDF mapping until a page-map artifact contract is added.

Mapping:

```text
source_pdf_page =
  source_page_start
  + (evidence_page_idx - evidence_page_index_base)

book PDF:
  pdf_doc_page_index = source_pdf_page - source_pdf_page_base

chunk PDF:
  pdf_doc_page_index = evidence_page_idx - evidence_page_index_base
```

## 6. Artifact hashes and custody

For source PDF, Markdown, and every indexing-enabled evidence JSON:

- [ ] Require a declared SHA-256.
- [ ] Recompute SHA-256 in Section 4.
- [ ] Reject mismatches.
- [ ] Preserve `sha256_custody`.
- [ ] Preserve opaque `upstream_fingerprint` separately.
- [ ] Do not interpret the upstream fingerprint as SHA-256.
- [ ] Exclude opaque fingerprints from `index_input_sha256` v1.

## 7. Canonical `index_input_sha256`

Canonicalize:

- [ ] canonicalization version;
- [ ] project and book identity;
- [ ] `chunk_id`;
- [ ] `evidence_unit_id` and alias basis;
- [ ] optional `section3_unit_id`;
- [ ] document and revision identity;
- [ ] nullable `conversion_run_id`;
- [ ] source PDF SHA-256 and page count;
- [ ] Markdown SHA-256 and encoding;
- [ ] indexing-enabled evidence JSON role, SHA-256, and schema version;
- [ ] page mapping;
- [ ] coordinate declarations.

Exclude:

- [ ] absolute paths;
- [ ] timestamps;
- [ ] output paths;
- [ ] caller-provided readiness;
- [ ] custody labels;
- [ ] opaque upstream fingerprints.

Behavior:

- [ ] Section 4 recomputes the digest.
- [ ] Compare it with the declared `index_input_sha256`.
- [ ] Reject mismatch before indexing.
- [ ] Use the full digest as exact snapshot identity.
- [ ] Do not require a separate `dock_snapshot_id` in v1.

## 8. Validator decomposition

- [ ] Preserve `validate_section4_input_dock()` for common/base use.
- [ ] Make `conversion_run_id` optional in the common validator without weakening source identity.
- [ ] Add `validate_section4_index_input()` for strict indexing-specific validation.
- [ ] Compute normalized readiness/blockers in Section 4.
- [ ] Do not require the connector to predict Section 4 blocker arrays.
- [ ] Keep review-panel fixture dock compatibility tests green.

## 9. CLI and dispatch corridor

Add:

```text
build-index-from-dock
  --project <PROJECT>
  --input-dock <PATH>
  --out-dir 08_correction_workbench
```

Dispatch:

```text
build_parser()
→ command_build_index_from_dock()
→ load_section4_input_dock()
→ validate_section4_input_dock()
→ validate_section4_index_input()
→ verify artifact hashes
→ compute and verify index_input_sha256
→ build_index_rows_from_dock_unit()
→ write existing conversion-index outputs
→ write index_input_receipt.json
→ verify inputs unchanged
```

- [ ] No ambiguous legacy flags in v1.
- [ ] No `--chunk`, `--page-start`, `--page-end`, `--markdown-only`, or `--json-only` initially.
- [ ] Reuse row parsers where safe.
- [ ] Share the final index/summary writer where safe.
- [ ] Do not route legacy `build-index` through the new command.

## 10. Dock-built row provenance

Every dock-built row should add:

```text
project_id
book_id
chunk_id
evidence_unit_id
evidence_unit_id_basis
section3_unit_id
document_id
revision_id
conversion_run_id
index_input_sha256
dock_id
```

- [ ] Preserve existing generated row `unit_id`.
- [ ] Do not reuse the dock-local `unit_id` as the row ID.
- [ ] Preserve explicit evidence role instead of recalculating it from the path.
- [ ] Preserve source page and page-basis fields from explicit mapping.
- [ ] Preserve raw bbox as untrusted input geometry.

## 11. Output receipt

Write:

```text
08_correction_workbench/index_input_receipt.json
```

Minimum contents:

```yaml
schema_version: "section4.index_input_receipt.v1"
status: "ready | blocked"
dock_id: ""
index_input_sha256: ""

project_id: ""
chunk_id: ""
evidence_unit_id: ""
evidence_unit_id_basis: {}
section3_unit_id: null
document_id: ""
revision_id: ""
conversion_run_id: null

verified_artifacts: []
blockers: []
warnings: []
input_files_unchanged: true
```

- [ ] Receipt is an audit result, not evidence authority.
- [ ] It records normalized readiness computed by Section 4.
- [ ] It records declared and actual hashes where useful.
- [ ] It does not silently rewrite the input dock.

## 12. Focused acceptance tests

Required:

- [ ] valid null-run ingestion;
- [ ] real upstream run ID preserved;
- [ ] deterministic `index_input_sha256`;
- [ ] hash mismatch rejected;
- [ ] missing/unverifiable artifact rejected;
- [ ] ambiguous mapping rejected;
- [ ] `chunk_id` preserved;
- [ ] `evidence_unit_id` alias relation explicit;
- [ ] optional broader `section3_unit_id` preserved;
- [ ] dock-local `unit_id` not confused with Section 3 identity;
- [ ] unsupported role rejected;
- [ ] unknown indexing field outside `extensions` rejected;
- [ ] duplicate/conflicting role rejected;
- [ ] coordinate `unknown` preserved and dependent operation blocked;
- [ ] dock-built rows retain provenance;
- [ ] source inputs unchanged;
- [ ] legacy `build-index` behavior and tests unchanged.

Compatibility test:

- [ ] Explicit dock and legacy layout produce an equivalent canonical row projection.
- [ ] Do not require generated Section 4 row IDs or timestamps to match.

Canonical comparison fields:

```text
chunk_id
evidence_unit_id
source_layer
source_role
page_idx
source_pdf_page
block_index
line_index
span_index
text
raw_bbox
md_start
md_end
```

## 13. Regression corridor

Run:

```bash
python -m py_compile section4_correction_workbench.py

python -m pytest -q   -k "input_dock or build_index_from_dock or build_index"

python -m pytest -q
```

## 14. Stop conditions

Pause and report instead of accommodating if:

- [ ] nullable `conversion_run_id` affects downstream identity beyond dock ingestion;
- [ ] explicit row provenance requires changing legacy generated IDs;
- [ ] page mapping cannot be added without changing Section 3 naming;
- [ ] evidence-role selection requires a production default not supplied by Section 3;
- [ ] strict indexing validation breaks unrelated fixture-dock behavior;
- [ ] multiple evidence units become necessary;
- [ ] implementation requires fake legacy staging;
- [ ] source artifacts must be copied or modified;
- [ ] a broad monolith refactor becomes necessary.

## 15. Known deferred decision

Production Section 3 has not yet named the canonical evidence JSON role to set:

```yaml
include_in_index: true
```

This does not block implementation of:

```text
the mechanism
strict validation
explicit fixture role selection
receipt/hash/page/provenance behavior
```

It does block claiming a production default role.

## Definition of done

```text
build-index-from-dock accepts one explicit current Section 3 evidence unit,
preserves upstream identity distinctions,
recomputes exact index-input identity,
writes the existing index outputs plus a normalized receipt,
leaves legacy build-index unchanged,
and fails closed on ambiguity or unsupported claims.
```
