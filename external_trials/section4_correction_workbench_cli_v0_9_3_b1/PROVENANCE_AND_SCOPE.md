# Section 4 unwired review capsule

## Purpose and integration status

This directory is a bounded public review capsule for the current Section 4
correction-workbench candidate. It is published so a collaborator can inspect
the code and tests alongside the Sections 1–3 integration branch.

It is **not wired into the BookPipeline application**, is not a production
release, and does not establish whole-workflow or Section 3-to-Section 4
acceptance. The original source archive remains the custody artifact; this
directory contains only the selected files needed for technical review.

## Source custody

- Source archive:
  `section4_correction_workbench_cli_v0_9_3_beta2b3c2_1c_b1_dock_ingestion.zip`
- Archive SHA-256:
  `DC7845E14E7739EBC1100EC186F65604176020DCE2BCF46745254A2F12850232`
- Development period reported by the prompting user: approximately
  6–30 July 2026.
- Production account reported by the prompting user: a personal OpenAI
  ChatGPT account.
- Production relation reported by the prompting user: the Python implementation
  and accompanying files were generated through ChatGPT from user prompts; the
  user does not claim to have manually authored or injected external source
  code.

These statements record the reported production circumstances. They do not
purport to decide statutory authorship, copyright ownership, or any other legal
status, and they do not describe ChatGPT as a legal person or rightsholder.

## Licence and dependency boundary

No software licence is granted by this capsule. It is an unlicensed,
default-rights work in progress made public for technical review. Public
availability should not be read as permission to copy, modify, or redistribute
the material.

No dependency wheel, binary, installer, or vendored third-party source is
included. Dependencies are obtained separately. The implementation imports
Pillow and conditionally uses PyMuPDF for PDF indexing and crop rendering.

## Selected-file identities

The files below were extracted from the pinned archive without source edits:

| SHA-256 | Archive-relative file |
| --- | --- |
| `B7A7E2B0F65106B9E40417368E74F19414455BD16FF62F8EA3913E27211ECC5F` | `BUILD_INDEX_FROM_DOCK_IMPLEMENTATION_CHECKLIST.md` |
| `9133AF3E0F944D0EE2AB1E041CF58DFEC6245A0B1FC4866E0177A71DA732EFE1` | `README_SECTION4_CORRECTION_WORKBENCH_CLI.md` |
| `BFE8CC6644307B2B53E82D90D2B2822F93922BA1A9C42E4020905A7805DA0CD7` | `sample_locator_requests.semantic_probe.jsonl` |
| `95B0AC6C30E98A8BC90B23594C55A4D1D158464B00879E2BFE32881604776CA7` | `section4_correction_workbench.py` |
| `0032C3B7E0B3046FDD721B4A0AE4333CBA31CBD0411B17F8C92D0371B6FE0074` | `tests/test_section4_correction_workbench.py` |
| `215025B269D1A6D9ABAD441B0AB6BFED02CB0EAA3AC2387F43B264F508F3DB75` | `V093_BETA2B3C2_1C_B1_DOCK_INGESTION_RELEASE_NOTES.md` |

`PROVENANCE_AND_SCOPE.md` was added in the repository and therefore is not an
archive member.

## Review question

The immediate question is whether this candidate provides a technically sound
Section 4 surface for the accepted Section 3 downstream-dock contract. Any
later integration, modularisation, licence choice, or broader publication
requires a separate decision based on that review.
