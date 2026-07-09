---
shelf_kind: version_context
stage: "3.4"
version: "3.4.8.9-architecture.8"
default_selected: true
review_status: current
physical_path: docs/version_notes/3.4.8.9-architecture.8/architecture_8_version_note.md
logical_path: app_context/docs/version_notes/3.4.8.9-architecture.8/architecture_8_version_note.md
---

# Version Note — 3.4.8.9-architecture.8

## Stem

This patch prepares the future API workflow panel without trusting the old,
incomplete API state judgement logic.

## Branch

Added pure contracts:

```text
api_workflow_operations.py
chunk_selection.py
legacy_api_operation_adapters.py
```

Architecture.8 defines:

```text
stable API operation handles
manageable future one-button workflow presets
explicit chunk-selector parsing
legacy command compatibility hints
```

No behavior movement:

```text
no API submit/poll/fetch extraction
no one-button UI
no state-machine recommendation
no timeout policy
no automatic retry/reupload/refetch
no report schema change
```

Added/updated legacy handles:

```text
S3-LH-021 stable API operations vs unstable state judgement
S3-LH-022 chunk selection is project-scoped
S3-LH-023 legacy individual buttons are compatibility operation surfaces
S3-LH-024 state-derived bulk selectors are not stable yet
S3-LH-025 one-button API should mean a named workflow option
```

## Return

Architecture.8 gives future state-machine work fixed operation handles to select
from. Architecture.9 can define state-machine recommendations without inventing
commands or silently changing legacy behavior.
