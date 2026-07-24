# Design Principle — Tri-Editable Mediation Surfaces

## Stem

Interactive-heavy outer forms should not be hard-coded as assistant-only, user-only, or machine-only structures.

Examples:

- assistant shelf types
- assistant packet selection
- note/checkpoint placement
- legacy assumption handles
- investigation ledgers
- naming/nomenclature policy
- future adoption workflows

The pressure is that each actor sees a different part of the truth:

```text
user:
  practical real-world purpose and judgment

assistant:
  classification, refactoring, memory/offload, explanation

script/manager:
  repeatability, validation, installation, packet generation
```

If only one actor can edit the structure, the collaboration breaks.

## Branch

Use a tri-editable contract.

```text
assistant editable:
  assistant can propose shelf kinds, handles, labels, classifications, and destinations

user editable:
  user can correct, rename, add, remove, or override categories in plain text/config

script parsable:
  manager/script can validate and act on the same source without hidden assumptions
```

Preferred outer form:

```text
docs/assistant_shelf_policy.md
assistant_shelf_policy.json
```

or:

```text
docs/collaboration_policy/
  assistant_shelf_policy.md
  assistant_shelf_policy.json
  legacy_handle_registry.md
  legacy_handle_registry.json
```

The Markdown file is the human/assistant explanation surface.

The JSON file is the script/manager authority surface.

They should be generated/validated together.

## Rule

For interactive-heavy mediating forms:

```text
do not hard-code the taxonomy as the only source of truth
do not require only manual editing
do not require only assistant editing
do not make machine config unreadable to humans
```

## Manager implication

For assistant shelf types, manager should support:

```text
list shelf types
add shelf type
edit shelf type
remove/deprecate shelf type
validate shelf policy
export shelf policy to assistant packet
scan custom shelf roots declared by policy
```

Example custom type:

```json
{
  "shelf_kind": "piggy_notes",
  "file_kind": "markdown",
  "physical_pattern": "docs/piggy_notes/{file_name}",
  "logical_pattern": "app_context/docs/piggy_notes/{file_name}",
  "default_selected": false,
  "description": "A note containing pig emoticons."
}
```

## Return

This principle may be relaxed for simple internal mechanics, but should be default for collaboration-heavy forms.

A future assistant should treat hard-coded interactive taxonomies as suspicious unless they are mirrored by user-editable and script-validated policy.
