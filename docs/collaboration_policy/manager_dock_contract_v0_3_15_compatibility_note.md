---
assistant_shelf:
  shelf_kind: collaboration_policy
  file_kind: markdown
  status: active
  lifecycle: persistent_until_replaced
  update_frequency: durable
  stage: "3.4"
  version: "3.4.8.9-architecture.3-policy.3"
  default_selected: true
  review_status: current
  physical_path: docs/collaboration_policy/manager_dock_contract_v0_3_15_compatibility_note.md
  logical_path: app_context/docs/collaboration_policy/manager_dock_contract_v0_3_15_compatibility_note.md
  can_be_reclassified: true
  can_be_obsoleted: true
  can_change_policy: true
---

# Manager v0.3.15 Dock Compatibility Note for Book Pipeline Architecture.4+

Status: active collaboration policy  
Audience: future assistants, user, Manager patch authors, Book Pipeline patch authors  
Purpose: freeze Book Pipeline architecture.4 and near-future Book Pipeline patches to the current Manager v0.3.15 docking surface until a tested replacement dock exists.

---

## Stem

Book Pipeline can continue modularizing while Manager internals are under construction only if the external dock stays stable.

Working metaphor:

```text
Keep the dock stable.
Other parts of the harbor can be under construction.
The dock itself may evolve later, but only through a versioned and tested replacement.
```

Current practical rule:

```text
Book Pipeline architecture.4+ targets the Manager v0.3.15 dock.
Book Pipeline patches must not depend on unreleased Manager 0.3.16 internals.
```

Manager 0.3.16 may create package skeletons and import contracts, but it must not move install/update behavior. Future Manager patches may redesign the dock only after golden dock compatibility tests exist.

---

## Branch

### 1. Current dock fields safe for Book Pipeline patches

Book Pipeline patches may use these current patch-contract fields:

```text
VERSION.json
required_files
install_roots
assistant_shelf_type_deposits
assistant_shelf_deposits
assistant_shelf_note_updates
notes
version
name
base_version
created_at
```

Book Pipeline architecture.4 should continue to declare every new file through `required_files`.

When package folders are needed, use:

```json
{
  "install_roots": [
    "book_pipeline_core",
    "docs"
  ]
}
```

Use `docs` as an install root only for note/policy/documentation patches.

### 2. Current dock fields not safe as requirements yet

Book Pipeline patches must not require these until Manager support is implemented and tested:

```text
dock_contract_version
required_packages
patch-local smoke_tests
manager_min_version enforcement
new strict VERSION.json schema behavior
new packet profile behavior
Manager 0.3.16 package internals
```

`manager_min_version` may still be written as metadata for human visibility, but Book Pipeline patches must not rely on Manager v0.3.15 enforcing it.

### 3. Current smoke-test assumption

Book Pipeline patches should assume smoke tests come from the managed app config, not patch-local `VERSION.json`.

Expected stable smoke coverage:

```text
python -m py_compile book_pipeline.py
python -m py_compile {app_file}
python -c "import book_pipeline"
python -m unittest discover -s tests -v
```

Patch authors should still add tests to `tests/` and include them in `required_files`.

### 4. Manager commands treated as stable dock

Future assistants should treat these Manager CLI commands as the current dock surface for Book Pipeline work:

```text
inspect-patch
install-update
smoke-test
status
diff
export-diff
git-log
git-tags
history
version-ledger
export-reentry-packet
export-repo-snapshot
scan-assistant-packet-shelf
export-selected-assistant-packet
assistant-packet-shelf-policy
```

Do not require renamed or replacement commands until a new dock contract is explicitly installed and tested.

### 5. Assistant shelf deposit pattern for Book Pipeline notes

When a Book Pipeline patch creates a durable note, use `assistant_shelf_deposits`.

Example:

```json
{
  "assistant_shelf_deposits": [
    {
      "source_path": "docs/collaboration_policy/manager_dock_contract_v0_3_15_compatibility_note.md",
      "target_path": "docs/collaboration_policy/manager_dock_contract_v0_3_15_compatibility_note.md",
      "shelf_kind": "collaboration_policy",
      "file_kind": "markdown",
      "status": "active",
      "lifecycle": "persistent_until_replaced",
      "update_frequency": "durable",
      "stage": "3.4",
      "version": "3.4.8.9-architecture.3-policy.3",
      "default_selected": true,
      "reason": "Pins Book Pipeline architecture.4+ to the current Manager v0.3.15 docking surface until a tested replacement dock exists."
    }
  ]
}
```

This keeps the note selectable in the Manager UI/CLI assistant packet shelf.

### 6. Parallel development rule

Manager and Book Pipeline may develop in parallel only under this split:

```text
Book Pipeline:
  may continue architecture.4+ using current v0.3.15 dock fields

Manager 0.3.16:
  may create app_update_manager_core package skeleton/import tests/docs only

Manager:
  must not change install/update behavior until golden dock compatibility tests exist
```

If Manager work touches any dock-critical behavior, pause Book Pipeline patching until compatibility is proven.

Dock-critical behavior includes:

```text
inspect_patch
validate_patch_contract
copy_allowed_patch_files
install-update behavior
archive_patch
extract_patch_notes
smoke test runner
assistant shelf install operations
git commit/tag behavior
assistant packet scan/export behavior
```

### 7. Future dock evolution rule

The dock should not remain frozen forever.

Future adjustable dock work may introduce:

```text
dock_contract_version
adapter layer
golden dock harness
required_packages
patch-local smoke_tests
strict VERSION.json schema validation
packet profile tests
```

But those belong to later Manager work after skeleton/import-contracts and golden dock compatibility tests.

Until then:

```text
Do not make Book Pipeline patches depend on future dock fields.
```

---

## Return

Architecture.4 and near-future Book Pipeline patches are safe to continue if they obey this compatibility line:

```text
Use current Manager v0.3.15 dock fields.
Declare new files explicitly.
Use install_roots for package/doc roots.
Register durable notes through assistant_shelf_deposits.
Do not require Manager 0.3.16 internals or future dock fields.
```

This note should remain active until replaced by a tested `dock_contract_version` protocol or a Manager golden dock harness.
