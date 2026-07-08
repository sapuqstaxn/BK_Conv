# Shared Mechanics Contract

This folder will own boring reusable mechanics only.

Allowed future responsibilities:
- CSV read/write helpers
- JSON read/write helpers
- path normalization
- grouped report-policy primitives
- naming/page-range parser helpers
- schema/version helper primitives

Not allowed:
- section-specific workflow decisions
- Section 3 retry/refetch decisions
- Section 5 assembly order decisions
- manager install behavior


## System-wide nomenclature

Architecture.4 adds `shared/nomenclature.py` for project-scoped directory/file
names. This module is allowed because it is generic and does not decide any
section workflow.

Rule:

```text
CSV may summarize, audit, or cache.
CSV must not be the primary identity authority.
```

Shared nomenclature may detect wrong project/role/descriptor evidence from a
filename. It must not perform storage migration or decide whether a Section 3
artifact is valid.
