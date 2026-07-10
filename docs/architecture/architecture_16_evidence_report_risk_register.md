# Architecture.16 — Evidence and Historical Report Risk Register

Architecture.16 adds a report-only classification layer before patch staging,
cleanup preview, report archiving, or adoption work. It inventories registered
Section 3 evidence surfaces and report lineage, then records uncertainty rather
than converting age, duplication, or regenerability into deletion authority.

## Principle

These relations remain separate:

```text
old artifact != disposable artifact
same filename != same content
same content != same evidentiary role
same chunk != duplicate evidence
newer report != authoritative report
regenerable report != information-equivalent replacement
```

Architecture.16 therefore records evidence role, lineage, dependencies, content
fingerprints where bounded/safe, and unresolved authority questions.

## Command

```bash
python book_pipeline.py section3-evidence-report-risk-register --project <project>
```

Optional upstream refresh:

```bash
python book_pipeline.py section3-evidence-report-risk-register \
  --project <project> \
  --refresh-return-practice
```

The command may regenerate Architecture.15 reports when explicitly requested.
It does not apply patches or mutate evidence/report history.

## Passive inventory boundary

The evidence inventory reads existing registered surfaces:

```text
04_normalized_mineru/<chunk>/<canonical markdown>
04_normalized_mineru/<chunk>/evidence/**
04_normalized_mineru/<chunk>/original_return
03_return_inbox/api/**/result ZIPs and extracted return trees
03_return_inbox/client registered/manual return source trees
```

Outside-register raw orphan adoption remains deferred. Architecture.16 does not
port, name, register, or adopt external orphan files.

Content hashing is bounded. Large files/directories are recorded as
`not_hashed_large_*` rather than forcing expensive hashing or making a false
duplicate claim.

## Reports

```text
07_reports/section3_evidence_risk_register.csv
07_reports/section3_evidence_relationships.csv
07_reports/section3_report_lineage_register.csv
07_reports/section3_report_conflict_register.csv
07_reports/section3_cleanup_risk_candidates.csv
07_reports/section3_evidence_report_risk_summary.csv
```

### Evidence risk register

The evidence register classifies:

```text
active_evidence
supporting_evidence
historical_evidence
duplicate_candidate
conflicting_evidence
unregistered_evidence
missing_expected_evidence
unknown_role
```

A content fingerprint match creates a relationship row. It does not by itself
authorize deletion. Same content with different evidentiary roles is explicitly
preserved as a different relation from same-role duplication.

### Report lineage register

The report register records:

```text
producer command/version
declared input surfaces
missing declared inputs
downstream consumers
registry and freshness state
supersedes/superseded-by relations
regeneration contract state
information-equivalence proof state
```

A known producer and present inputs can make a report regenerable, but
Architecture.16 still records information equivalence as unproven unless future
logic establishes a stronger contract. Historical reports remain immutable.

### Conflict and cleanup-risk registers

Unexpected lineage, stale path references, missing producer/input contracts, and
superseded/historical states enter review rows. Cleanup-risk rows are preparation
for a later preview architecture only.

Every cleanup-risk row keeps:

```text
candidate_state = review_required
cleanup_allowed = no
mutation_allowed = no
apply_allowed = no
```

## Rehearsal/debug feedback

Evidence/report contradictions can point back to Architecture.15 practice rows.
Repeated manual resolutions should become tested classifier/lineage fixes rather
than permanent invisible edits.

## Non-mutation contract

Architecture.16 must not:

- delete, move, rename, archive, or rewrite evidence
- replace or edit historical reports in place
- stage or apply status overrides
- deposit manual returns
- perform duplicate cleanup
- register or adopt outside-system orphans
- execute API operations
- spend tokens

## Durable handles

```text
S3-LH-056 age alone cannot determine evidence/report disposability
S3-LH-057 content duplication and evidentiary duplication are separate
S3-LH-058 safe regenerability requires producer, inputs, and equivalence proof
S3-LH-059 historical reports remain immutable; corrections use lineage/patch records
S3-LH-060 repeated evidence/report debugging patterns should become tested logic fixes
```
