# Book Pipeline collaboration policy patch — assistant packet memory and version-note sorting

This is a policy-only patch. It does not change Book Pipeline runtime behavior.

It installs a durable collaboration-policy note explaining:

- where version notes belong
- why `applied_notes/` is not the normal assistant-memory shelf
- how assistants should classify unmarked Markdown files
- how patch authors should use `assistant_shelf_deposits`
- how patch authors should use `assistant_shelf_note_updates`
- how future assistants should ask users for filtered assistant packets or historical context

Recommended selected assistant packet filters after install:

```text
stage: global + current stage
update_frequency: durable + per_version + per_stage
shelf_kind: collaboration_policy + design_principle + architecture_doc + stage_checkpoint + version_context
```
