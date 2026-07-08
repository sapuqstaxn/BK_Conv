---
assistant_shelf:
  shelf_kind: collaboration_policy
  file_kind: markdown
  status: active
  lifecycle: persistent_until_obsoleted
  update_frequency: durable
  stage: global
  default_selected: true
  physical_path: docs/collaboration_policy/assistant_packet_operating_protocol.md
  logical_path: app_context/docs/collaboration_policy/assistant_packet_operating_protocol.md
  can_be_reclassified: true
  can_be_obsoleted: true
  can_change_policy: true
---

# Assistant Packet Operating Protocol

Status: active collaboration policy  
Audience: future assistants and human collaborators  
Purpose: prevent undifferentiated Markdown pile-up and preserve working memory across chats, versions, and stages.

## Stem

A selected assistant packet is a curated working-memory shelf. It is not the whole repo and not the whole history.

Future assistants should understand that they may create, classify, deposit, obsolete, or request retrieval of notes. Notes should not pile up randomly at the repo root. They should be assigned to an assistant shelf category and stored where the policy says they belong.

## Branch

### What future assistants may do

A future assistant may:

```text
create a new version note
create a stage checkpoint
create or update a design principle
create or update a collaboration policy
create an investigation handle
mark a note obsolete
ask the user to retrieve a historical packet, repo snapshot, Git tag, or full-forensic assistant packet
propose a new shelf kind when existing kinds do not fit
```

The assistant should explain why the note belongs to that category and whether it should be included in future packets by default.

### Tri-editable rule

Interactive-heavy mediation surfaces should be:

```text
assistant editable
user editable
script parsable
```

Use this pattern where possible:

```text
Markdown:
  human/assistant explanation

JSON/YAML/frontmatter:
  script-parsable authority

Manager CLI/UI:
  validation and safe mutation layer
```

Do not let only one side own the policy:

```text
only user edits:
  assistant may miss it and scripts may break

only assistant edits:
  may not fit practical workflow

only machine edits:
  taxonomy becomes pinned down and hard to correct
```

### Known shelf kinds

Common shelf kinds include:

```text
version_context:
  version-specific bridge notes, patch notes, current-version explanations

stage_checkpoint:
  stage compression notes, e.g. 3.4 to 3.5 transition

design_principle:
  durable principles that should persist until replaced or obsoleted

collaboration_policy:
  durable assistant/user/manager workflow rules

architecture_doc:
  architecture maps, RFCs, section contracts

investigation_handle:
  unresolved assumptions, legacy handles, return-later questions

obsolete:
  notes explicitly superseded or turned off

custom:
  allowed when assistant/user need a new category, e.g. piggy_notes
```

A shelf kind is not sacred. Assistant/user may add, rename, split, merge, or obsolete shelf kinds when the existing taxonomy creates pressure.

### Update frequency

Use update frequency to reduce context pile-up:

```text
per_run:
  changes almost every run

per_version:
  changes during each patch/version

per_stage:
  changes at stage checkpoints

durable:
  normally persists across versions

open_handle:
  unresolved investigation

archived_handle:
  closed or summarized investigation

obsolete:
  intentionally not active
```

### Lifecycle

Use lifecycle to decide whether a note should carry forward:

```text
persistent_until_obsoleted:
  include across versions until explicitly obsolete

persistent_until_replaced:
  include until a replacement is declared

version_scoped:
  include for the relevant version only unless requested

stage_scoped:
  include for the relevant stage only unless requested

investigation_open:
  include while the handle is unresolved

investigation_closed:
  keep retrievable, not always included

obsolete:
  do not include by default

experimental:
  include only when selected/requested
```

### Where new notes should go

Prefer these physical repo paths:

```text
docs/version_notes/<version>/<file_name>.md
docs/stage_notes/<stage>/<file_name>.md
docs/design_principles/<file_name>.md
docs/collaboration_policy/<file_name>.md
docs/architecture/<file_name>.md
docs/investigations/<version-or-stage>/<file_name>.md
docs/obsolete/<version-or-stage>/<shelf_kind>/<file_name>.md
```

Avoid writing new long-term notes at the repo root unless they are user-facing README files.

### How a patch can deposit a note

If the manager supports `assistant_shelf_deposits`, a patch `VERSION.json` may include:

```json
{
  "assistant_shelf_deposits": [
    {
      "source_path": "docs/collaboration_policy/assistant_packet_operating_protocol.md",
      "target_path": "docs/collaboration_policy/assistant_packet_operating_protocol.md",
      "shelf_kind": "collaboration_policy",
      "file_kind": "markdown",
      "status": "active",
      "lifecycle": "persistent_until_obsoleted",
      "update_frequency": "durable",
      "stage": "global",
      "default_selected": true,
      "reason": "Future assistants need to know how to create, classify, deposit, obsolete, and retrieve assistant shelf notes."
    }
  ]
}
```

If the manager does not support this field yet, include the file directly in the patch and list it in `required_files`. Then tell the user where it should live.

### What to do after creating or updating a note

When a future assistant creates or updates shelf notes, it should:

```text
1. assign shelf_kind, lifecycle, update_frequency, stage, and status
2. place the file in the policy path
3. include it in a patch or hand it to the user for placement
4. ask the user to install/place it
5. ask the user to export a new selected assistant packet if the new note is needed in the next chat
```

### Asking for historical context

A future assistant should ask the user for historical context when:

```text
the packet manifest says the packet is scoped and missing the needed version/stage
a note references a previous version not included in the packet
a design principle appears superseded but the replacement is missing
an investigation handle is closed but the conclusion is absent
source files are missing for the intended patch
the assistant is about to change architecture based on inferred history
```

Good requests:

```text
Please export a selected assistant packet with stages 3.3 and 3.4 plus durable notes.

Please retrieve the full-forensic packet for version 3.4.8.8.

Please provide the repo snapshot or Git tag for v3.4.8.9-architecture.3.

Please include obsolete/investigation handles for this area.
```

### What not to do

Do not:

```text
dump twenty new Markdown files at root
treat absent notes as deleted
treat one selected packet as the full project memory
make CSV files the authority for note identity
invent a new shelf kind without recording why
obsolete a note silently
```

## Return

This policy exists so the next assistant can continue the collaboration without guessing.

Core rule:

```text
If a note matters later, classify it, store it, make it selectable, and record how it should age.
```
