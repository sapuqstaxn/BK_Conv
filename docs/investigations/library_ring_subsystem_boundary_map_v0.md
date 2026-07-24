# Library Ring Subsystem Boundary Map V0

```yaml
status: investigation_open
date: 2026-07-24
object: map existing and prospective BookPipeline subsystems to components and references
adoption_authority: none
implementation_authority: none
```

This document is a boundary map, not an architecture adoption contract. It keeps
the current and future reference set visible while distinguishing:

- something already used by BookPipeline;
- a component that may be piloted through an adapter;
- a project whose interaction or data model should be studied;
- a contingency retained for changed conditions;
- a proposal that has not yet become a prototype.

`reference != dependency`, `candidate != adoption`, and `working code in one
section != an end-to-end library`.

## 1. Corrected starting condition

The current condition is:

- MinerU is the pinned conversion engine for the foreseeable practice.
- The current BookPipeline conversion path is approximately 70% developed.
- OCR and source-grounded correction remain partial.
- BookPipeline was designed around one conversion project at a time, not
  hundreds-book library management.
- The post-conversion usage cycle—registration, catalogue navigation,
  retrieval, reading, annotation, citation, and re-retrieval—is a proposal, not
  an implemented prototype.
- Large-scope web discovery can be performed by a web-search assistant. Its
  return enters the local system as a candidate scope and classification
  proposal, not as canonical library truth.

Confirmed repository substrate includes:

- `book_id` and per-project source metadata;
- MinerU exchange and normalized evidence;
- book-level Markdown assembly and chunk boundaries;
- reviewed `BK:` handle insertion and handle maps;
- per-return Markdown-to-MinerU/PDF provenance tracing;
- simple rule-driven OCR text replacements.

It does not yet establish:

- a catalogue across hundreds of books;
- stable deposited chapter/page units;
- catalogue classification with provenance;
- a retrieval service;
- a reading and citation interface;
- annotation anchors and lifecycle;
- re-retrieval of annotations and approved corrections.

## 2. Lifecycle and subsystem boundary

```mermaid
flowchart LR
    W["S0 Web scope discovery"] --> R["S1 Library registry and classification"]
    R --> C["S2 MinerU conversion"]
    C --> X["S3 Source-grounded correction"]
    X --> D["S4 Library materialization and deposit"]
    D --> Q["S5 Retrieval and navigation"]
    Q --> A["S6 Reading, annotation, and citation"]
    A --> U["S7 Curation, re-deposit, and re-retrieval"]
    U --> R
    U --> D
    G["S8 Git, validation, and assistant integration"] --- R
    G --- C
    G --- X
    G --- D
    G --- Q
    G --- A
    G --- U
```

### Status vocabulary

| Status | Meaning |
|---|---|
| `existing` | Implemented repository behavior exists and can be inspected |
| `partial` | Some behavior exists, but the subsystem contract is incomplete |
| `prospective` | Named from the usage cycle but not implemented |
| `external` | Performed outside BookPipeline and imported through a boundary |
| `cross_cutting` | Mediates several subsystems but does not own their domain truth |

### Subsystem map

| ID | Subsystem | Present status | Current/prospective ownership | Authoritative output |
|---|---|---|---|---|
| S0 | Web scope discovery | `external` | Web-search assistant discovers candidate books, existing classifications, and useful scope | Candidate scope return with source references |
| S1 | Library registry and classification | `partial → prospective` | Existing Section 1 registers one project/source; prospective library registry relates many deposited books and imported classifications | Stable book record plus classification assertions and provenance |
| S2 | MinerU conversion | `partial`, about 70% | Existing Sections 2–3 plan structure, exchange with MinerU, validate returns, and normalize evidence | Normalized MinerU evidence package with book/chunk/page identity |
| S3 | Source-grounded correction | `partial` | Existing Section 4, OCR rules, review reports, handles, and provenance diagnostics; prospective page/passage correction workflow | Reviewed correction or unresolved issue linked to source evidence |
| S4 | Library materialization and deposit | `partial → prospective` | Existing Section 5 assembles book Markdown; prospective materializer creates an indexable, readable, source-addressable book object | Deposited book manifest, readable text, structure map, and page/provenance map |
| S5 | Retrieval and navigation | `prospective` | Catalogue filtering, book/TOC/chapter/page navigation, lexical and optional semantic passage retrieval | Retrieval result resolving to canonical `book_id`, handle, and source page |
| S6 | Reading, annotation, and citation | `prospective` | Human/assistant reading surface; annotations and citations target deposited passages | Annotation/citation sidecar with resilient target selectors |
| S7 | Curation, re-deposit, and re-retrieval | `prospective` | Reconcile annotations and correction proposals, update canonical deposit after review, rebuild derived indexes | Approved change receipt, new deposit revision, and index rebuild receipt |
| S8 | Git, validation, and assistant integration | `cross_cutting`, partial | Git/GitHub, tests, App Update Manager, MCP/CLI adapters | Versioned change, validation result, and reviewable proposal |

## 3. Authority boundaries

### S0 — Web scope discovery

S0 may propose:

- candidate books;
- bibliographic metadata;
- existing web classifications;
- the initial search scope;
- why a book may be relevant.

S0 does not decide:

- local `book_id`;
- whether a book belongs in the library;
- the final local classification;
- conversion or repair readiness;
- whether a retrieved passage is adequate for the current use.

Imported classifications must preserve their source and review state:

```yaml
classification_assertion:
  label: mobile_app_architecture
  source_kind: web_search_return
  source_ref: search-return-2026-07-24
  status: imported
  # imported | confirmed | revised | rejected
```

### S1 — Library registry and classification

S1 owns many-book identity and catalogue facets. It must not own converted text
or a retrieval index. A generated catalogue may aggregate book manifests, but
the generated catalogue must be rebuildable.

### S2 — MinerU conversion

S2 owns conversion exchange and evidence normalization. It does not decide
library classification, reading value, or annotation meaning. MinerU remains
pinned; alternate converters are retained as benchmark or recovery references,
not active provider-neutral implementation work.

### S3 — Source-grounded correction

S3 owns the movement between a questionable converted passage and its source
evidence. It must distinguish:

- mechanical OCR/format correction;
- source-page or layout reconstruction;
- mathematical/pedagogical judgment;
- unresolved issues requiring later expertise.

### S4 — Library materialization and deposit

S4 bridges conversion output and use. It must create enough stable structure for
retrieval without pretending that a fully repaired book exists.

The minimum deposited book contract is:

```text
book manifest
  identity, source identity, edition, readiness, classifications

readable Markdown
  whole-book and/or chapter units with stable handles

structure/provenance map
  chapter/section hierarchy
  Markdown location
  source PDF page
  MinerU page/block coordinates where available
```

### S5 — Retrieval and navigation

S5 indexes S4 outputs. Its database, embeddings, lexical index, chunks, and
ranking scores are derived and disposable. A retrieval result is acceptable
only when it resolves back to canonical evidence:

```yaml
retrieval_result:
  book_id:
  chapter:
  section:
  source_page:
  handle:
  markdown_path:
  quoted_passage:
  classification_context:
  retrieval_mode:
```

Deterministic navigation precedes semantic retrieval:

```text
catalogue filter
→ book
→ TOC/chapter
→ page/handle
→ lexical passage search
→ optional semantic expansion
```

### S6 — Reading, annotation, and citation

S6 does not directly rewrite the deposited book. It records a reading,
annotation, citation, or correction proposal against a resilient target:

```text
book_id
+ deposit revision
+ deposited file
+ page marker/source page
+ stable handle when available
+ selected quote
+ surrounding-context hash
```

Character offsets and Markdown line numbers are display accelerators, not sole
identity.

### S7 — Curation, re-deposit, and re-retrieval

S7 closes the usage cycle:

```text
read passage
→ create annotation/correction proposal
→ review or curate
→ update canonical deposit if accepted
→ rebuild catalogue/retrieval index
→ retrieve the revised passage and annotation again
```

An annotation database that cannot be rebuilt or exported would become a second
authority and violate this boundary.

### S8 — Git, validation, and assistant integration

Git/GitHub records changes and mediates review. It is not automatically the
reader, catalogue, classification ontology, or retrieval interface. MCP and
assistant tools may retrieve and propose; they do not become content authority.

## 4. Component and reference ledger

The ledger deliberately retains inactive and future references.

| Project/reference | Subsystem relation | Relation now | What to use or study | What must not be ceded |
|---|---|---|---|---|
| [MinerU](https://github.com/opendatalab/MinerU) | S2, supports S3/S4 | **used / pinned** | PDF-to-Markdown/JSON conversion, formulas, tables, images, page/block evidence | Library identity, correction judgment, deposit, retrieval |
| [MinerU-Ecosystem](https://github.com/opendatalab/MinerU-Ecosystem) | S2, S8 | **interface reference / possible adapter source** | Official API, CLI, SDK, batch, MCP and result-access patterns | BookPipeline lifecycle and identity authority |
| [Docling](https://github.com/docling-project/docling) | S2–S4 | **structured-document reference** | Typed document model, provenance, hierarchy, serializer boundaries | Replacement of pinned MinerU or silent schema adoption |
| [Marker](https://github.com/datalab-to/marker) | S2/S3 | **contingency and benchmark** | Comparative block JSON, page geometry, conversion benchmarks | Active provider switch; model-weight licensing decision |
| [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | S2/S3 | **contingency and difficult-page reference** | OCR, PP-Structure coordinates, multilingual/scanned recovery | Default conversion route |
| [olmOCR](https://github.com/allenai/olmocr) | S2/S3 | **contingency and benchmark** | Difficult-layout recovery and evaluation corpus | Default local route without GPU/deployment warrant |
| [PyMuPDF4LLM](https://github.com/pymupdf/pymupdf4llm) | S2/S5 | **lightweight baseline / licence-gated contingency** | Born-digital extraction and page chunks | In-process adoption without AGPL/commercial review; replacement of MinerU Markdown |
| [MarkItDown](https://github.com/microsoft/markitdown) | S2/S4 | **generic-format contingency** | Lightweight Office/EPUB/text conversion | High-fidelity mathematical-book conversion |
| [Pandoc](https://github.com/jgm/pandoc) | S4 | **future packaging component/reference** | AST filters and Markdown-to-EPUB/HTML/export | Source provenance and repair decisions |
| [EbookLib](https://github.com/aerkalov/ebooklib) | S4 | **future packaging component/reference** | EPUB spine, navigation, resources, metadata | Semantic reconstruction |
| [EPUBCheck](https://github.com/w3c/epubcheck) | S4/S8 | **future validator** | Standards-validation gate and machine-readable failures | Content or pedagogical validation |
| [Calibre](https://github.com/kovidgoyal/calibre) | S1, S4–S6 | **library/metadata reference; possible external adapter** | Bibliographic fields, shelves, reader/export lifecycle; possible Archilles host | BookPipeline repair/provenance truth |
| [Zotero](https://github.com/zotero/zotero) | S0/S1/S6 | **retained upstream registry and reading reference** | Bibliography, candidate/source attachments, collections, annotations | Canonical converted Markdown and BookPipeline repair state |
| [llm-for-zotero](https://github.com/yilewang/llm-for-zotero) | S2, S5/S6 | **interaction reference** | MinerU cache, local parsing, citation/source-jump interaction | Canonical library or correction authority |
| [BookReconciler](https://github.com/Post45-Data-Collective/BookReconciler) | S1 | **future batch utility** | Edition/identifier enrichment, duplicate and work-level reconciliation | Local `book_id` and accepted match decisions |
| [Paperless-ngx](https://github.com/paperless-ngx/paperless-ngx) | S0/S1/S4/S7 | **lifecycle design reference** | Inbox, tags, durable document lifecycle, auditability | Mathematical reconstruction and final ontology |
| [GitHub MCP Server](https://github.com/github/github-mcp-server) | S8, supports all | **used ecosystem / control-plane reference** | Repository retrieval, issues, commits, pull requests, review operations | Library browsing ontology, passage identity, semantic truth |
| [Hypothesis](https://github.com/hypothesis/h) | S6/S7 | **annotation model reference** | Quote/context selectors, threaded discussion, annotation states | Local conversion and deposit authority |
| [Recogito Text Annotator](https://github.com/recogito/text-annotator-js) | S6 | **future embeddable component candidate** | Inline text selection, JSON annotations, create/update/delete events | Separate authoritative platform/database without export contract |
| [Recogito Studio](https://recogitostudio.org/) | S6/S7 | **collaborative annotation reference** | Standards-based multi-user annotation and discussion | Premature second application and permissions model |
| [FromThePage](https://github.com/benwbrum/fromthepage) | S3/S6/S7 | **correction-workspace design reference** | Source/text side-by-side review, page history, subject browsing | Migration into its storage/application architecture |
| [ProofreadPage](https://www.mediawiki.org/wiki/Extension:Proofread_Page) | S3/S7 | **page-state design reference** | Page-centred OCR review and validated/problematic state model | MediaWiki as canonical store |
| [INCEpTION](https://github.com/inception-project/inception) | S6/S7 | **curation/governance reference** | Annotator versus curator distinction, assisted annotation | Full ML-dataset platform adoption for V1 |
| [BookLore](https://github.com/booklore-app/booklore) | S4–S6 | **future reader/shelf reference** | Browsing, watched-folder intake, reader, annotations | Canonical Markdown, repair, handles, Git review |
| [Archilles](https://github.com/kasssandr/archilles) | S1, S5–S7 | **bounded retrieval pilot candidate** | Local hybrid search, filters, annotations, page labels, MCP, reindexing | Re-extraction replacing MinerU output; competing book/page identity; index as truth |
| [QMD](https://github.com/tobi/qmd) | S5/S8 | **lexical/local retrieval pilot or fallback** | Markdown indexing, SQLite FTS5/BM25, `search/get`, JSON and MCP | Content-hash doc IDs replacing BookPipeline handles |
| [MinerU Document Explorer](https://github.com/opendatalab/MinerU-Document-Explorer) | S5/S8 | **retrieval-interface reference / possible pilot** | `doc-toc`, `doc-read`, `doc-grep`, BM25 mode and MCP tools | LLM-maintained wiki as canonical library |
| [RAG-Anything](https://github.com/HKUDS/RAG-Anything) | S5/S7 | **future multimodal/semantic reference** | MinerU adapter and multimodal retrieval patterns | Graph/index growth treated as understanding or evidence authority |

## 5. Existing BookPipeline placement

The present Section 1–7 architecture remains useful but does not cover the whole
library ring:

| Existing section | Current contribution | New boundary pressure |
|---|---|---|
| Section 1 — Intake | One project, source PDF, workspace registry | S1 needs many-book catalogue and imported scope/classification assertions |
| Section 2 — Book structure | TOC/chapter/source planning | S4/S5 need a deposited, queryable structure map |
| Section 3 — MinerU exchange | Conversion transport, validation, normalization | Remains S2; should not absorb library management |
| Section 4 — Review/image | Image/math review prototypes | S3 needs complete source-grounded correction and issue lifecycle |
| Section 5 — Assembly | Book Markdown, handles, line maps | S4 needs stable deposited units and page/structure maps |
| Section 6 — Storage/report/migration | Storage discipline and derived reports | Must distinguish canonical deposits from rebuildable catalogue/index products |
| Section 7 — App Update Manager | Patch install, versions, assistant packets | Part of S8; does not become the library UI |

Prospective S1 and S4–S7 should not be forced into the old numerical sections
before a vertical usage-cycle prototype reveals their real boundaries.

## 6. First vertical usage-cycle prototype

The next prototype should not be described as "retrieval only." It must test the
smallest complete use and return cycle:

```text
register one deposited book
→ classify it with one imported and one locally revised assertion
→ find it through catalogue filtering
→ navigate its TOC to one chapter/page
→ retrieve and read a passage
→ create an annotation with a source-grounded citation
→ re-retrieve both the passage and annotation
```

Candidate service operations:

```text
register_scope_return(...)
register_deposited_book(...)
list_books(filters...)
get_structure(book_id)
search_passages(query, filters...)
read_passage(book_id, handle | page | section)
annotate_passage(target, body...)
cite_passage(target, style...)
rebuild_index(...)
search_annotations(query, filters...)
```

This vertical slice crosses S1, S4, S5, S6, and S7. S2 and S3 supply its input
but should not determine its library interface.

## 7. Questions left open by this map

1. Is the canonical readable deposit one assembled Markdown file, chapter files,
   or both with one declared source form?
2. How will the per-return provenance map become a book-level page/handle map?
3. Which classifications are necessary for the first real use case, and which
   are merely attractive metadata?
4. Can Archilles ingest MinerU-derived Markdown and preserve BookPipeline
   identities without re-extracting the PDF?
5. Should annotations remain repository sidecars, or can an external store
   demonstrate reliable export/rebuild before adoption?
6. What citation must be reproducible when the Markdown is repaired and a new
   deposit revision is created?

These are prototype questions, not invitations to settle a final ontology.
