---
assistant_shelf:
  shelf_kind: collaboration_policy
  file_kind: markdown
  status: active
  lifecycle: persistent_until_obsoleted
  update_frequency: durable
  stage: global
  default_selected: true
  review_status: current
  physical_path: docs/collaboration_policy/assistant_packet_memory_and_version_note_policy.md
  logical_path: app_context/docs/collaboration_policy/assistant_packet_memory_and_version_note_policy.md
---

# Assistant Packet Memory and Version Note Policy

## Stem

This policy exists to stop important assistant/user working notes from piling up
as random Markdown files or disappearing from filtered assistant packets.

The collaboration surface is tri-editable:

```text
assistant editable
user editable
script parsable
```

The manager may help install, scan, filter, and export these notes, but the
meaning of a note should remain visible to both assistant and user.

## Current boundary

Manager `0.3.15` can scan collaboration-policy shelves and dynamic `docs/**`
Markdown better than earlier versions.

However, do not assume arbitrary unmarked Markdown in a patch root will be
automatically sorted as a version note.

Reliable classification currently comes from one of these:

```text
1. path convention
2. Markdown frontmatter
3. VERSION.json assistant_shelf_deposits / assistant_shelf_note_updates
4. manager shelf policy / registry
```

If none of these exists, the file is only an unclassified candidate.

## Version note sorting rule

Version notes belong in:

```text
docs/version_notes/<version>/<file_name>.md
```

Example:

```text
docs/version_notes/3.4.8.9-architecture.4/architecture_4_patch_notes.md
```

Recommended frontmatter:

```yaml
---
assistant_shelf:
  shelf_kind: version_context
  file_kind: markdown
  status: active
  lifecycle: version_scoped
  update_frequency: per_version
  stage: 3.4
  version: 3.4.8.9-architecture.4
  default_selected: true
  review_status: current
---
```

Do not use `applied_notes/` as the normal home for assistant memory.
`applied_notes/` is manager installation history. Version notes should be
first-class shelf files under `docs/version_notes/`.

## Patch-carried version note rule

If an assistant creates a version note while producing a patch, the preferred
patch shape is:

```json
{
  "assistant_shelf_deposits": [
    {
      "source_path": "docs/version_notes/3.4.8.9-architecture.4/architecture_4_patch_notes.md",
      "target_path": "docs/version_notes/3.4.8.9-architecture.4/architecture_4_patch_notes.md",
      "shelf_kind": "version_context",
      "file_kind": "markdown",
      "status": "active",
      "lifecycle": "version_scoped",
      "update_frequency": "per_version",
      "stage": "3.4",
      "version": "3.4.8.9-architecture.4",
      "default_selected": true,
      "reason": "Version-scoped note created by the assistant during this patch."
    }
  ]
}
```

The file may also be included directly at the target path in the patch. The
deposit metadata tells the manager and future assistant what kind of note it is.

## Unmarked Markdown compatibility rule

If an assistant or user finds an old unmarked Markdown file:

```text
docs/some_folder/some_note.md
```

do not delete it and do not guess silently.

Treat it as:

```yaml
assistant_shelf:
  shelf_kind: unclassified_doc
  file_kind: markdown
  status: active
  lifecycle: experimental
  update_frequency: open_handle
  stage: 3.4
  default_selected: false
  review_status: needs_review
```

Then ask the user whether to reclassify it as one of:

```text
version_context
stage_checkpoint
design_principle
collaboration_policy
architecture_doc
investigation_handle
obsolete
custom shelf kind
```

## Frontmatter insertion workflow

When the user uploads a working note or old file and asks the assistant to sort
it, the assistant should return a top-frontmatter block to insert.

The assistant should target keys, not line numbers.

Stable operation:

```text
find top --- frontmatter block
find assistant_shelf.<key>
replace value with allowed value
if key is missing, add it
if value is unknown, mark review_status: needs_review
```

Lines are volatile. YAML keys are the stable handles.

## Common frontmatter templates

### Collaboration policy

```yaml
---
assistant_shelf:
  shelf_kind: collaboration_policy
  file_kind: markdown
  status: active
  lifecycle: persistent_until_obsoleted
  update_frequency: durable
  stage: global
  default_selected: true
  review_status: current
---
```

### Design principle

```yaml
---
assistant_shelf:
  shelf_kind: design_principle
  file_kind: markdown
  status: active
  lifecycle: persistent_until_obsoleted
  update_frequency: durable
  stage: global
  default_selected: true
  review_status: current
---
```

### Stage checkpoint

```yaml
---
assistant_shelf:
  shelf_kind: stage_checkpoint
  file_kind: markdown
  status: active
  lifecycle: stage_scoped
  update_frequency: per_stage
  stage: 3.4
  default_selected: true
  review_status: current
---
```

### Investigation handle

```yaml
---
assistant_shelf:
  shelf_kind: investigation_handle
  file_kind: markdown
  status: active
  lifecycle: investigation_open
  update_frequency: open_handle
  stage: 3.4
  default_selected: false
  review_status: needs_review
---
```

### Obsolete note

```yaml
---
assistant_shelf:
  shelf_kind: obsolete
  file_kind: markdown
  status: obsolete
  lifecycle: obsolete
  update_frequency: obsolete
  stage: 3.4
  default_selected: false
  review_status: closed
  obsoleted_by: ""
---
```

## Patch-driven tag update rule

If a patch needs to update an existing note's status/tags, use
`assistant_shelf_note_updates` in `VERSION.json`.

Example:

```json
{
  "assistant_shelf_note_updates": [
    {
      "target_path": "docs/collaboration_policy/old_protocol.md",
      "operation": "mark_obsolete",
      "updates": {
        "status": "obsolete",
        "lifecycle": "obsolete",
        "update_frequency": "obsolete",
        "default_selected": false,
        "obsoleted_by": "docs/collaboration_policy/assistant_packet_memory_and_version_note_policy.md",
        "reason": "Replaced by the consolidated memory/version-note policy."
      }
    }
  ]
}
```

If an operation word is unknown, the manager/assistant should not silently
mutate the file. Mark it:

```yaml
review_status: needs_review
requested_operation: "<unknown operation>"
```

and ask whether the operation should be added to policy.

## New shelf kind rule

If a patch needs a new shelf kind, it should declare it before depositing notes
into it.

Example:

```json
{
  "assistant_shelf_type_deposits": [
    {
      "shelf_kind": "piggy_notes",
      "file_kind": "markdown",
      "physical_template": "docs/piggy_notes/{file_name}",
      "logical_template": "app_context/docs/piggy_notes/{file_name}",
      "description": "A note containing pig emoticons.",
      "lifecycle": "experimental",
      "update_frequency": "durable",
      "stage": "global",
      "default_selected": false
    }
  ]
}
```

Then deposit the file through `assistant_shelf_deposits`.

## Selected assistant packet rule

After durable notes change, the assistant should ask the user to export/upload a
fresh selected assistant packet.

Recommended filters for continuing architecture work:

```text
stage:
  global + current stage, e.g. 3.4

update_frequency:
  durable + per_stage + per_version + open_handle when needed

shelf_kind:
  collaboration_policy
  design_principle
  architecture_doc
  stage_checkpoint
  version_context
  investigation_handle when relevant
```

If context seems missing, ask for:

```text
historical selected assistant packet
repo snapshot
Git tag / commit
full forensic packet
specific old note
```

Do not silently infer from partial context.

## Return

Current practical workflow:

```text
1. Assistant writes a note.
2. Assistant chooses shelf_kind/lifecycle/stage/update_frequency.
3. Assistant either:
   a. places the note under the correct docs/ shelf path in a patch, or
   b. gives the user frontmatter + target path to place manually.
4. User installs patch or places file.
5. User exports a filtered assistant packet.
6. Future assistant reads this policy and continues without random Markdown pileup.
```

Future manager TODO, not required now:

```text
Automatically classify unmarked root-level patch Markdown as version-note candidates
and stage them for review instead of installing them randomly.
```
