# Section 3 API Workflow Handles

Status: active investigation handle file  
Created in: `3.4.8.9-architecture.9`

## Stem

The API workflow contains relatively fixed operations, but the state judgement
layer is not stable enough to automate. This file keeps uncertain workflow
assumptions visible with provenance so they do not have to remain in chat memory.

## Handles

### S3-LH-026 — API batch-failure termination policy is undefined

Current status: architecture9 records gate vocabulary only.  
Risk: future workflow may continue after failed batch without user awareness.  
Future action: define explicit gate before automatic multi batch continuation.  
Provenance: `architecture9_api_upload_workflow_plan_contract`.

### S3-LH-027 — token accommodation is upload planning, not recovery judgement

Current status: capacity planning helpers are pure and network free.  
Risk: state machine may mix token capacity with failure recovery.  
Future action: keep upload planning helpers separate from recovery recommender.  
Provenance: `architecture9_api_upload_workflow_plan_contract`.

### S3-LH-028 — manual upload can reuse partition and batch plan without API token state

Current status: lane contract declares manual can share plan but human owns middle states.  
Risk: api specific workflow may wrongly absorb manual lane.  
Future action: keep api upload plan and manual upload plan shareable but lane aware.  
Provenance: `architecture9_api_upload_workflow_plan_contract`.

### S3-LH-029 — one-button API means named workflow preset, not universal recovery

Current status: architecture8 presets and architecture9 workflow loops are non executing contracts.  
Risk: broad one button hides untested states.  
Future action: expose manageable fixed workflow options before state machine automation.  
Provenance: `architecture9_api_upload_workflow_plan_contract`.

### S3-LH-030 — handle provenance should live in durable handle files

Current status: dedicated api workflow handle md and json added.  
Risk: uncertain assumptions stay only in chat memory or inline code.  
Future action: deposit future uncertain api workflow assumptions in handle ledgers.  
Provenance: `user_architecture9_instruction`.

### S3-LH-031 — workflow foundation should stay above token-allocation details

Current status: architecture9 models workflow loops and lane contracts while reusing token helpers.  
Risk: patch may fill low level budget details before workflow and lane collaboration are clear.  
Future action: treat token allocation as one branch of upload workflow not the whole workflow.  
Provenance: `user_architecture9_instruction`.

## Return

Use these handles as warning labels when connecting workflow operations to future
state-machine recommendations. Do not silently remove a handle; supersede it with
a newer handle or mark it resolved in JSON.
