---
assistant_shelf:
  shelf_kind: design_principle
  file_kind: markdown
  status: active
  lifecycle: persistent_until_obsoleted
  update_frequency: durable
  stage: global
  default_selected: true
  physical_path: docs/design principle/modularity_as_slices_and_bridges_design_principle.md
  logical_path: app_context/docs/design principle/modularity_as_slices_and_bridges_design_principle.md
  design_handle: DP-MOD-001
  can_be_reclassified: true
  can_be_obsoleted: true
---

# Design Principle — Modularity as Slices and Bridges

Design handle: `DP-MOD-001`
Status: active
Scope: Book Pipeline architecture and manager assistant-packet workflow

## Stem

Modularization is not only a code-layout goal. It is also a collaboration and
memory-management goal.

If the manager still hands future assistants one giant context dump, then the
work of modularizing the Book Pipeline is partially wiped out at the
collaboration layer.

The packet, patch, and note system should preserve modularity:

```text
code lane:
  source modules, tests, contracts, wrappers

git/version lane:
  VERSION.json, tags, applied notes, rollback/backtrack handles

explanation/memory lane:
  architecture docs, design principles, stage checkpoints, version notes,
  investigation handles
```

These lanes are distinct, but not detached.

## Branch

### Principle 1 — Narrow focus is a working lens, not an ontology

A future assistant may focus on one slice:

```text
Section 3 identity helpers
manager shelf policy
architecture notes
version cleanup
```

But the assistant must not assume:

```text
I see one island, therefore nothing else matters.
```

The correct dialectic is:

```text
islands + bridges + ships
```

Meaning:

```text
island:
  local module/slice with its own contract

bridge:
  declared dependency, shared danger zone, cross-section proposal, or stable API

ship:
  controlled movement between islands: patch, migration, adoption, reclassification,
  version handoff, investigation handle
```

### Principle 2 — Every slice should declare connection pressure

A modular slice should record:

```text
owned responsibilities
non-owned responsibilities
shared danger zones
incoming dependencies
outgoing dependencies
legacy assumptions
uncertain handles
cross-section proposals
tests that guard the boundary
```

This prevents the narrow-minded fantasy:

```text
all modules are by themselves, so I do not need to care about the others
```

### Principle 3 — Manager packets should preserve modular work

Assistant packet profiles should support different work modes:

```text
architecture_spine:
  contracts, docs, models, naming, report schemas, stage notes

implementation_slice:
  selected modules, relevant tests, wrappers, VERSION.json

policy_memory:
  collaboration_policy, design_principles, shelf registry, version notes

git_forensic:
  git log, tags, applied notes, install history

full_forensic:
  everything, only when explicitly needed
```

The default should not be a full-repo context dump.

### Principle 4 — Explanatory files are part of the architecture

Design principles, version notes, stage checkpoints, and investigation handles
are not random Markdown. They are part of the development system.

They should be:

```text
assistant editable
user editable
script parsable
```

They should carry shelf metadata through frontmatter or patch deposit metadata.

## Practice

When an assistant works on a module or architecture slice, it should leave
connection handles such as:

```text
shared danger zone:
  this helper affects Section 3 and Section 5 identity matching

cross-section proposal:
  Section 3 page_range_handle may become a shared locator, but chunk_id remains
  Section 3 conversion identity

legacy handle:
  old upload_manifest.csv is compatibility surface, not future identity authority

return route:
  future patch should revisit whether this belongs in shared/nomenclature.py or
  section3_conversion_exchange/naming.py
```

When a patch deposits or changes notes, it should use `VERSION.json` fields such
as:

```json
{
  "assistant_shelf_deposits": [
    {
      "source_path": "docs/design_principles/modularity_as_slices_and_bridges.md",
      "target_path": "docs/design_principles/modularity_as_slices_and_bridges.md",
      "shelf_kind": "design_principle",
      "file_kind": "markdown",
      "status": "active",
      "lifecycle": "persistent_until_obsoleted",
      "update_frequency": "durable",
      "stage": "global",
      "default_selected": true
    }
  ]
}
```

## Anti-patterns

Avoid:

```text
whole-repo packets by default
random Markdown piles
CSV as identity authority
module isolation fantasy
undocumented shared danger zones
renaming files without identity parser support
changing a section without marking its bridges
```

## Return

A good modular assistant packet should let the next assistant say:

```text
I know which island I am on.
I know which bridges matter.
I know which ships are allowed.
I know when to ask for historical packets, full source, or another section.
```

A good architecture patch should make one slice easier to work on while making
its connections more visible, not less.
