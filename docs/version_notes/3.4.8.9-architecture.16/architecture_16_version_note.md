# Book Pipeline 3.4.8.9-architecture.16

## Change

Adds the Section 3 evidence and historical-report risk register.

New command:

```bash
python book_pipeline.py section3-evidence-report-risk-register --project <project>
```

New reports:

```text
section3_evidence_risk_register.csv
section3_evidence_relationships.csv
section3_report_lineage_register.csv
section3_report_conflict_register.csv
section3_cleanup_risk_candidates.csv
section3_evidence_report_risk_summary.csv
```

## Behaviour

- passively inventories registered normalized/API/manual evidence surfaces
- records bounded content fingerprints where safe
- separates content matches from evidentiary-role matches
- records report producer/input/downstream lineage
- distinguishes regenerability from information-equivalence proof
- keeps historical reports immutable
- emits review-only cleanup-risk candidates
- feeds contradictions back toward rehearsal/debugging and tested logic fixes

## Safety

No evidence/report file is deleted, moved, renamed, archived, rewritten, staged,
or applied. No status override, manual return deposit, external orphan adoption,
API operation, or token spend is introduced.

Every cleanup-risk candidate keeps:

```text
cleanup_allowed = no
mutation_allowed = no
apply_allowed = no
```

## Packaging

The patch uses the Manager-safe overlay shape with `VERSION.json` at archive
root and explicit required files/deposits.
