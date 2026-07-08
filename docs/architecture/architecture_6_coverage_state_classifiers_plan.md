# Architecture.6 — Section 3 coverage/recovery state classifiers

## Pressure

Section 3 reports currently collapse several different questions into legacy
fields:

```text
task/API state
artifact/download state
page coverage state
normalization/evidence state
recovery action
```

That makes one-button API work fragile and makes manual/client/web returns look
like failed API tasks.

## Concrete practice

Architecture.6 extracts only pure classifiers:

```text
coverage_state.py
  classify_task_state
  classify_artifact_state
  classify_page_coverage
  classify_normalization_state
  classify_manual_acquisition_state
  lane_tracks_api_middle_states

recovery_policy.py
  RecoveryDecision
  classify_recovery_class
```

Compatibility wrappers stay in `book_pipeline.py`.

## Non-goals

No API submit/poll/fetch extraction.  
No report-builder movement.  
No Streamlit UI movement.  
No legacy adoption.  
No file renaming.  

## Return

The next safe patch should use these helpers inside existing report code one
decision at a time while keeping old report columns stable.
