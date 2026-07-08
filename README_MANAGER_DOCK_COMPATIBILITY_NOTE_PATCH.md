# Book Pipeline dock compatibility policy patch

This is a documentation/collaboration-policy deposit patch. It does not change Book Pipeline runtime behavior.

It installs:

```text
docs/collaboration_policy/manager_dock_contract_v0_3_15_compatibility_note.md
```

Purpose:

```text
Freeze Book Pipeline architecture.4 and near-future patch assumptions to the current Manager v0.3.15 dock.
```

The note clarifies that Book Pipeline patches may use current Manager-supported fields such as:

```text
required_files
install_roots
assistant_shelf_deposits
assistant_shelf_note_updates
```

and must not depend on future/unreleased dock features such as:

```text
dock_contract_version
required_packages
patch-local smoke_tests
Manager 0.3.16 internals
```

The patch registers the note through `assistant_shelf_deposits` so Manager UI/CLI packet selection can include it as a durable collaboration policy.

No code behavior changes.
