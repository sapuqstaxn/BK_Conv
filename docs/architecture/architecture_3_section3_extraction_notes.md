# Architecture.3 Section 3 extraction notes

## Stem

Architecture.2 extracted only boring shared helpers. It intentionally avoided
moving Section 3 logic because Section 3 is the stress-test section: identity,
physical upload partitions, API token planning, return ingestion, normalization,
page coverage, and recovery classes all collide there.

The goal for Architecture.3 should be to reduce Section 3 mental load without
moving command behavior yet.

## Branch

### Finding 1 — extract models/schemas before commands

Do not move submit/poll/fetch/refetch commands first.

Move these first:

```text
book_pipeline_core/sections/section3_conversion_exchange/
  models.py
  report_schemas.py
  naming.py
```

Reason: Section 3 commands are still entangled with project paths, reports,
upload manifests, API state, and normalization. Schemas and pure naming/model
helpers are safer extraction boundaries.

### Finding 2 — page range handle is global-looking but identity-sensitive

The naming form:

```text
..._p0001-p0040_...
```

is a valuable locator pattern. It should be formalized, but not treated as the
sole durable identity.

Recommended identity split:

```text
chunk_id:
  durable project-local conversion chunk identity

page_range_handle:
  parseable locator pattern, e.g. p0001-p0040

source_page_start / source_page_end:
  authoritative numeric coordinates

partition_revision:
  future r01/r02 marker when a chunk is downscaled/repartitioned

source_pdf_fingerprint:
  future guard against adopting chunks from the wrong source PDF revision
```

### Finding 3 — shared owns boring mechanics; Section 3 owns conversion lifecycle

Shared helpers should own:

```text
CSV IO
JSON IO
text IO
timestamp formatting
generic name sanitation
natural sort
basic path normalization
```

Section 3 should own:

```text
chunk identity lifecycle
partition identity
upload partition rows
API request batch rows
return identity rows
page coverage rows
recovery classes
refetch/retry policy
```

### Finding 4 — report non-duplication policy is shared, but Section 3 is first customer

The no-duplicate report policy should become shared in a later patch, but it
should be extracted from Section 3 pressure carefully:

```text
book_pipeline_core/shared/report_policy.py
```

Then Section 3 can implement:

```text
section3_conversion_exchange/reports.py
```

### Finding 5 — avoid a giant global schema module

Do not create one global `schema.py` containing every section's report columns.
That would recreate the monolith.

Use section-local schemas:

```text
shared/schema_tools.py
sections/section3_conversion_exchange/report_schemas.py
sections/section5_assembly/report_schemas.py
sections/section6_storage/report_schemas.py
```

## Return

Recommended Architecture.3 scope:

```text
3.4.8.9-architecture.3
  extract Section 3 models/report schemas/naming contracts
  no command behavior movement
  no legacy upload adoption
  no API behavior change
```

Recommended Architecture.4 scope:

```text
3.4.8.9-architecture.4
  extract Section 3 pure planning helpers
  token planning
  request batch grouping
  page range handle inventory
  still no submit/poll/fetch command movement
```
