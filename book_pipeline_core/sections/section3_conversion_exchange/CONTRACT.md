# Section 3 Conversion Exchange Contract

Section 3 owns the concrete conversion exchange lifecycle.

Owns:
- conversion chunk identity
- page-range handles such as `p0001-p0040`
- physical upload partitions
- `02_upload_queue/` compatibility storage
- MinerU API token/request planning
- API submit/poll/fetch/refetch/retry coordination
- return identity and artifact validation
- page coverage
- normalization/evidence adoption into active packages

Does not own:
- Section 2 book semantics, except as advisory input
- Section 4 image semantic review
- Section 5 final book assembly
- Manager install/update policy

Identity rule:
- `page_range_handle` is a global locator pattern.
- `chunk_id` is the durable project-local conversion identity.
- `source_page_start` / `source_page_end` remain authoritative numeric coordinates.
