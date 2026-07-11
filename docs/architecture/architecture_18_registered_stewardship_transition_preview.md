# Architecture.18 — Registered Stewardship Transition Preview

## 1. Stem pressure

Architecture.16 classified evidence and historical reports. Architecture.17
made temporary intervention intentions append-only and reviewable. The next
pressure is not yet to clean or adopt material, but to make possible
stewardship movements intelligible without allowing a preview to impersonate
permission.

The principal contradiction is:

```text
The system must condense recurring stewardship practice enough to compare,
debug, and later stage it.

The system must not collapse historical, evidentiary, and situated judgment
into a boolean such as "safe" or "adopted".
```

Architecture.18 therefore treats cleanup as a family of movements and keeps
registered correspondence separate from evidence recognition, coverage,
normalization, and workflow re-entry.

## 2. Branch field

### Scientist — practice field: phenomenon and contradiction

The scientific reading established:

- cleanup eligibility is relational, not an intrinsic property of a file;
- visibility reduction, authority retirement, historical preservation,
  supersession, relocation review, and material-removal review are distinct;
- registered identity does not prove content correspondence;
- content correspondence does not prove evidence, coverage, normalization, or
  workflow re-entry;
- same content does not collapse distinct provenance or historical roles;
- external outside-register orphan adoption remains deferred.

### Architect — practice field: artifact shape and authority

The shared artifact is a `StewardshipTransitionProposal`, not a deletion or
adoption command. It relates:

```text
subject
current role
proposed movement
separate effect surfaces
supporting grounds
blocking uncertainty
preservation obligations
required judgment
basis fingerprint
future re-entry route
```

The proposal separates these effect surfaces:

```text
visibility
authority
evidence
workflow re-entry
location
material existence
```

No row contains action authority.

### Engineer — practice field: contracts and failure containment

Architecture.18 fixes:

- deterministic proposal identity based on subject, movement, and registered
  chunk;
- basis fingerprints derived from current source reports;
- explicit supporting-ground and blocking codes;
- explicit preservation obligations;
- `observed`, `review_required`, `blocked`, and `stale` preview states;
- separate human/assistant judgment questions;
- no stage, mutation, or apply authority;
- debugging rather than nearest-category coercion.

The authoritative drift comparison remains future work. Architecture.18 records
the basis at generation time; a later staging layer must compare it against
current source state.

### Developer — practice field: narrow realization

The implementation is one pure module:

```text
book_pipeline_core/sections/section3_conversion_exchange/
  stewardship_transition_preview.py
```

It consumes existing Architecture.14–17 reports. It does not create a second
filesystem evidence scanner or generalized rule engine.

Named derivation surfaces handle:

- report stewardship transitions;
- evidence stewardship transitions;
- registered-return transitions;
- debugging questions;
- deterministic summaries.

One subject may emit several proposals. Proposal rows are merged only when the
same subject, movement, and registered chunk produce the same deterministic
proposal identity. Content hashes never define subject identity.

### Tester — practice field: adversarial falsification

The Architecture.18 suite checks:

- equal content with different provenance remains distinct;
- supersession, historical preservation, and routing review may coexist;
- material-removal review is blocked without equivalence/dependency proof;
- manual-deposit candidates prove correspondence only;
- staged source references attach provenance without depositing evidence;
- contradictory page proof enters debugging;
- evidence, coverage, normalization, and re-entry remain separate;
- staged status intent cannot impersonate re-entry;
- outside-register material remains deferred;
- proposal IDs are deterministic while basis fingerprints change with source
  observations;
- empty project state remains valid;
- every output keeps stage, mutation, and apply authority closed.

## Command

```bash
python book_pipeline.py \
  section3-stewardship-transition-preview \
  --project <project>
```

Optional upstream refreshes remain explicit:

```bash
--refresh-return-stewardship
--refresh-return-practice
--refresh-evidence-risk
--refresh-patch-staging
```

## Reports

```text
07_reports/
  section3_stewardship_transition_preview.csv
  section3_stewardship_transition_debug_questions.csv
  section3_stewardship_transition_summary.csv
```

## Safety boundary

Architecture.18 does not:

- stage a stewardship transition;
- change status;
- deposit or copy a return;
- normalize material;
- change authority or default routing;
- move, rename, archive, or delete evidence;
- rewrite historical reports;
- prove or apply adoption;
- execute API operations or spend tokens.

Every proposal carries:

```text
stage_family_supported = no
mutation_allowed = no
token_spend_allowed = no
apply_allowed = no
```

## 3. TCYMO return

The implementation changes the question from:

```text
Which files can be cleaned or adopted?
```

to:

```text
Which stewardship movement is being proposed, what distinct effects would it
have, what proof supports it, what uncertainty blocks it, what history must
survive, and which judgment remains with the user or future assistant?
```

The fixed practice is intentionally narrow: identity, grounds, effects,
blocking reasons, preservation obligations, basis fingerprints, and debugging
routes. Authority remains outside the preview. External orphan registration and
all mutation families remain future work.
