# C2.1c-b.1 Dock-Ingestion Candidate Release Notes

## Scope

Adds a bounded `build-index-from-dock` corridor for one explicit, hash-pinned
Section 3 evidence unit.

## Added

```text
section4.index_input.v1
section4.index_input.c14n.v1
section4.index_input_receipt.v1
build-index-from-dock
```

The command:

```text
loads one section4.input_dock.v0 JSON object
validates common read-only input artifacts
strictly validates the versioned indexing extension
recomputes artifact SHA-256 values
recomputes and verifies index_input_sha256
uses explicit page mapping and evidence roles
preserves Section 3 provenance on index rows
writes existing index outputs plus index_input_receipt.json
verifies inputs remain unchanged
```

## Identity

```text
chunk_id:
  authoritative Section 3 chunk identity

evidence_unit_id:
  explicit v0 alias of chunk_id

section3_unit_id:
  optional broader Section 3 unit identity

input-dock unit_id:
  Section-4-local compatibility handle

conversion_run_id:
  optional upstream execution identity

index_input_sha256:
  exact validated indexing-snapshot identity
```

## Compatibility

Legacy `build-index` remains unchanged and continues to scan
`04_normalized_mineru`.

No production default is introduced for selecting `content_list`, `middle`,
`layout`, or another evidence role. The connector must declare
`include_in_index` explicitly.

## Non-goals

```text
no multi-unit indexing
no Section 3 normalization
no fake legacy staging
no monolith refactor
no semantic or geometry trust elevation
no source mutation
```
