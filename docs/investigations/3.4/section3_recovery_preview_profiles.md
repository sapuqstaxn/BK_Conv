# Section 3 Recovery Preview Profiles

Status: active investigation handle file  
Created in: `3.4.8.9-architecture.11`

## Stem

Recovery state judgement is more changeable than the fixed Section 3 workflow
operations. The preview layer should therefore stay switchable and patchable
until real projects exercise the pending, failed, missing, retry, and manual
return states.

## Branch

Built-in profiles:

```text
prototype_safe
  Shows workflow recommendation rows as dry-run advisory rows.
  Emits no command queue and permits no mutation.

observe_only
  Shows observed states and gates but hides actionable workflow operations.

routing_experiment
  Exposes the current routing matrix for comparison tests only.
```

Patchable profile rule:

```text
A profile may change how recommendations are presented.
A profile must not execute recovery.
A profile must not become source-of-truth state policy by accident.
```

## Return

Promote a profile only after preview rows match real project practice. If a
profile becomes misleading, suppress or supersede it through a later patch rather
than rewriting the whole state-machine layer.
