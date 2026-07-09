# Architecture 11 — Section 3 API Recovery Workflow Preview

Status: implemented in `3.4.8.9-architecture.11`  
Base: `3.4.8.9-architecture.10`

## Stem

Architecture.10 can recommend a workflow route from explicit state axes, but the
state-decision layer is still provisional. We have not exercised every real API
state: pending forever, failed batch continuation, missing return route,
retry/repartition revision, and manual returns that satisfy a slot without API
lineage.

The pressure is to make recommendations visible without turning them into an
apply queue.

## Branch

Architecture.11 adds dry-run preview helpers:

```text
api_recovery_preview_profiles.py
api_recovery_preview.py
```

The preview row is:

```text
existing Section 3 rows
→ architecture.10 recommendation
→ switchable preview profile
→ advisory CSV row
```

Preview profiles are deliberately small:

```text
prototype_safe
observe_only
routing_experiment
```

They can also be created from a mapping/JSON-like object. This keeps the
changeable state-decision presentation patchable instead of embedding it in one
giant fixed state-machine object.

Default output:

```text
07_reports/section3_api_recovery_workflow_preview.csv
07_reports/section3_api_recovery_workflow_preview_summary.csv
```

The preview is allowed to write reports only. It does not execute commands,
rename files, move evidence, enforce timeout policy, retry conversions, refetch
downloads, reupload PDFs, or spend tokens.

## Danger-zone declaration

```text
Touched section:
  Section 3 conversion_exchange

Shared artifacts touched:
  New report only

Other sections affected:
  No Section 4 or Section 5 behavior change

Schemas changed:
  New preview report schema only

Mutation functions changed:
  No

Dry-run/report behavior:
  New dry-run preview rows from existing Section 3 report rows

Tests:
  profile switchability
  preview row construction
  summary grouping
  book_pipeline compatibility wrapper
```

## Return

Architecture.11 makes recovery judgement inspectable without making it
authoritative. Future UI/CLI work can show this report as a preview, but an
apply/driver patch must be explicit and separately approved.
