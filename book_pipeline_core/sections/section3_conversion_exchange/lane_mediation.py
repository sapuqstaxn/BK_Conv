"""Section 3 lane movement mediation contracts.

Architecture.12 records repeatable movement surfaces behind API-lane upload and
recovery work.  The point is not to rename work as "labour"; it is to pin the
more stable mediating forms that let the same movement be practiced again while
old reports, folders, and commands still overlap with the new architecture.

Pure contract module only: no submit, poll, fetch, retry, reupload, normalize,
evidence movement, report cleanup, timeout enforcement, or token spend.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Iterable, Sequence

from .api_workflow_operations import ApiMutationLevel, ApiWorkflowOperation
from .lanes import ConversionLane


LANE_MEDIATION_SCHEMA_VERSION = "section3.lane_mediation_map.v1"


class Section3MovementStatus(StrEnum):
    ACTIVE_CONTRACT = "active_contract"
    REPORT_ONLY = "report_only"
    LEGACY_COMPATIBLE = "legacy_compatible"
    EXPLICIT_CONFIRMATION_REQUIRED = "explicit_confirmation_required"
    POLICY_MISSING = "policy_missing"
    POSTPONED = "postponed"


class Section3MovementGroup(StrEnum):
    INITIAL_UPLOAD = "initial_upload"
    RECOVERY = "recovery"
    BACKGROUND_SHARED = "background_shared"
    MANUAL_LANE_BRIDGE = "manual_lane_bridge"
    ORPHAN_ADOPTION = "orphan_adoption"


class Section3MediatingForm(StrEnum):
    PROJECT_SCOPE_IDENTITY = "project_scope_identity"
    PAGE_RANGE_PARTITION = "page_range_partition"
    TOKEN_BUDGET_RECORD = "token_budget_record"
    REQUEST_BATCH_PLAN = "request_batch_plan"
    OPERATION_HANDLE_SEQUENCE = "operation_handle_sequence"
    API_TASK_STATE_REPORT = "api_task_state_report"
    RETURN_ACQUISITION_RECORD = "return_acquisition_record"
    RETURN_NOMENCLATURE_GATE = "return_nomenclature_gate"
    NORMALIZATION_CONTRACT = "normalization_contract"
    COVERAGE_PROOF_REPORT = "coverage_proof_report"
    EVIDENCE_PACKAGE_CONTRACT = "evidence_package_contract"
    REPORT_REGISTRY_CONTRACT = "report_registry_contract"
    ADOPTION_ALIAS_RECORD = "adoption_alias_record"


@dataclass(frozen=True)
class MediatingFormContract:
    form: Section3MediatingForm
    label: str
    carries_movement_by: str
    stable_under_obstruction: str
    variable_practice_note: str = ""
    handle_ids: tuple[str, ...] = ("S3-LH-040", "S3-LH-041")

    def as_report_row(self) -> dict[str, str]:
        return {
            "schema_version": LANE_MEDIATION_SCHEMA_VERSION,
            "form_id": self.form.value,
            "label": self.label,
            "carries_movement_by": self.carries_movement_by,
            "stable_under_obstruction": self.stable_under_obstruction,
            "variable_practice_note": self.variable_practice_note,
            "handle_ids": ";".join(self.handle_ids),
        }


@dataclass(frozen=True)
class LaneMovementContract:
    movement_id: str
    lane: ConversionLane
    sequence_order: int
    group: Section3MovementGroup
    practice_label: str
    stable_mediating_form: Section3MediatingForm
    obstruction_context: str
    repeatable_code_surface: str
    old_practice_overlap: str
    operation_handles: tuple[ApiWorkflowOperation, ...] = ()
    shared_service: str = ""
    mutation_boundary: ApiMutationLevel = ApiMutationLevel.REPORT_ONLY
    current_status: Section3MovementStatus = Section3MovementStatus.ACTIVE_CONTRACT
    variable_practice_note: str = ""
    reused_by_lanes: tuple[ConversionLane, ...] = ()
    handle_ids: tuple[str, ...] = ("S3-LH-040", "S3-LH-041")
    notes_code: str = ""

    def as_report_row(self) -> dict[str, str]:
        return {
            "schema_version": LANE_MEDIATION_SCHEMA_VERSION,
            "lane": self.lane.value,
            "sequence_order": str(self.sequence_order),
            "movement_id": self.movement_id,
            "movement_group": self.group.value,
            "practice_label": self.practice_label,
            "stable_mediating_form": self.stable_mediating_form.value,
            "obstruction_context": self.obstruction_context,
            "repeatable_code_surface": self.repeatable_code_surface,
            "operation_handles": ";".join(op.value for op in self.operation_handles),
            "shared_service": self.shared_service,
            "mutation_boundary": self.mutation_boundary.value,
            "current_status": self.current_status.value,
            "old_practice_overlap": self.old_practice_overlap,
            "variable_practice_note": self.variable_practice_note,
            "reused_by_lanes": ";".join(lane.value for lane in self.reused_by_lanes),
            "handle_ids": ";".join(_dedupe(self.handle_ids)),
            "notes_code": self.notes_code,
        }


def _dedupe(values: Iterable[str]) -> tuple[str, ...]:
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return tuple(out)


def _normalize_lane(value: ConversionLane | str | None) -> ConversionLane | None:
    if value in {None, ""}:
        return None
    if isinstance(value, ConversionLane):
        return value
    text = str(value).strip().lower().replace("-", "_")
    aliases = {
        "api": ConversionLane.API_MANAGED,
        "api_managed": ConversionLane.API_MANAGED,
        "manual": ConversionLane.PLANNED_MANUAL,
        "planned_manual": ConversionLane.PLANNED_MANUAL,
        "external": ConversionLane.EXTERNAL_ADOPTION,
        "external_adoption": ConversionLane.EXTERNAL_ADOPTION,
        "orphan": ConversionLane.EXTERNAL_ADOPTION,
        "adoption": ConversionLane.EXTERNAL_ADOPTION,
        "orphan_adoption": ConversionLane.EXTERNAL_ADOPTION,
    }
    if text in aliases:
        return aliases[text]
    return ConversionLane(text)


def _normalize_operation(value: ApiWorkflowOperation | str) -> ApiWorkflowOperation:
    if isinstance(value, ApiWorkflowOperation):
        return value
    text = str(value or "").strip().lower().replace("-", "_")
    for operation in ApiWorkflowOperation:
        if text in {operation.value, operation.name.lower()}:
            return operation
    raise ValueError(f"Unknown API workflow operation: {value!r}")


MEDIATING_FORM_CONTRACTS: dict[Section3MediatingForm, MediatingFormContract] = {
    Section3MediatingForm.PROJECT_SCOPE_IDENTITY: MediatingFormContract(
        Section3MediatingForm.PROJECT_SCOPE_IDENTITY,
        "Project/chunk/page/lane/revision identity",
        "keeps each conversion object locatable without depending on a CSV path cell",
        "legacy folders and reports may overlap with canonical names",
    ),
    Section3MediatingForm.PAGE_RANGE_PARTITION: MediatingFormContract(
        Section3MediatingForm.PAGE_RANGE_PARTITION,
        "Page-range partition",
        "turns source PDF scope into explicit upload or manual conversion slots",
        "page limits and old chunk names keep colliding with desired upload shape",
    ),
    Section3MediatingForm.TOKEN_BUDGET_RECORD: MediatingFormContract(
        Section3MediatingForm.TOKEN_BUDGET_RECORD,
        "Project-level token budget record",
        "records which API capacity pool is allowed to carry selected chunks",
        "tokens and budgets change faster than project-level accounting",
        "manual lane can skip API token spend while reusing partition planning",
    ),
    Section3MediatingForm.REQUEST_BATCH_PLAN: MediatingFormContract(
        Section3MediatingForm.REQUEST_BATCH_PLAN,
        "Request batch plan",
        "groups assigned chunks into repeatable API-safe request batches",
        "remote limits and batch-failure policy are unsettled",
    ),
    Section3MediatingForm.OPERATION_HANDLE_SEQUENCE: MediatingFormContract(
        Section3MediatingForm.OPERATION_HANDLE_SEQUENCE,
        "Operation handle sequence",
        "binds movement to fixed handles such as submit_selected or fetch_selected",
        "state judgement changes faster than operation names",
    ),
    Section3MediatingForm.API_TASK_STATE_REPORT: MediatingFormContract(
        Section3MediatingForm.API_TASK_STATE_REPORT,
        "API task-state report",
        "makes asynchronous remote middle states inspectable before recovery",
        "old API runs may have task ids, urls, errors, or only partial traces",
    ),
    Section3MediatingForm.RETURN_ACQUISITION_RECORD: MediatingFormContract(
        Section3MediatingForm.RETURN_ACQUISITION_RECORD,
        "Return acquisition record",
        "separates result-url/download/fetch/refetch observations from normalization",
        "valid work may exist as url, zip, extracted folder, or manual drop",
    ),
    Section3MediatingForm.RETURN_NOMENCLATURE_GATE: MediatingFormContract(
        Section3MediatingForm.RETURN_NOMENCLATURE_GATE,
        "Return nomenclature gate",
        "derives expected canonical targets before rename/adoption",
        "legacy aliases and downloaded names cannot be silently trusted",
        "canonical spelling may evolve while the visible gate prevents hidden identity authority",
    ),
    Section3MediatingForm.NORMALIZATION_CONTRACT: MediatingFormContract(
        Section3MediatingForm.NORMALIZATION_CONTRACT,
        "Normalization contract",
        "turns raw returns into active Section 3 evidence packages",
        "return shapes differ across API, web, client, retry, and manual deposits",
    ),
    Section3MediatingForm.COVERAGE_PROOF_REPORT: MediatingFormContract(
        Section3MediatingForm.COVERAGE_PROOF_REPORT,
        "Coverage proof report",
        "answers whether the slot is satisfied after upload/recovery/manual work",
        "raw evidence, normalized chunks, and legacy reports can disagree",
    ),
    Section3MediatingForm.EVIDENCE_PACKAGE_CONTRACT: MediatingFormContract(
        Section3MediatingForm.EVIDENCE_PACKAGE_CONTRACT,
        "Evidence package contract",
        "preserves files, manifests, and aliases so downstream sections see stable packages",
        "duplicate cleanup and legacy adoption can destroy provenance if rushed",
    ),
    Section3MediatingForm.REPORT_REGISTRY_CONTRACT: MediatingFormContract(
        Section3MediatingForm.REPORT_REGISTRY_CONTRACT,
        "Report registry contract",
        "keeps report creation/update/removal visible and grouped",
        "reports can become stale or mistaken for identity authority",
    ),
    Section3MediatingForm.ADOPTION_ALIAS_RECORD: MediatingFormContract(
        Section3MediatingForm.ADOPTION_ALIAS_RECORD,
        "Adoption alias record",
        "holds orphan/legacy return identity until safe adoption policy exists",
        "loose returns may be useful but unsafe to normalize blindly",
    ),
}


LANE_MOVEMENT_CONTRACTS: tuple[LaneMovementContract, ...] = (
    LaneMovementContract(
        "api_scope_identity_guard", ConversionLane.API_MANAGED, 10, Section3MovementGroup.BACKGROUND_SHARED,
        "keep each API slot project-scoped before upload or recovery",
        Section3MediatingForm.PROJECT_SCOPE_IDENTITY,
        "legacy names and report rows may omit project identity",
        "naming.format_canonical_conversion_stem; naming.parse_any_section3_name",
        "legacy chunk ids remain aliases",
        shared_service="identity_authority",
        reused_by_lanes=(ConversionLane.PLANNED_MANUAL, ConversionLane.EXTERNAL_ADOPTION),
        handle_ids=("S3-LH-032", "S3-LH-036", "S3-LH-040", "S3-LH-041"),
        notes_code="identity_guard_before_movement",
    ),
    LaneMovementContract(
        "api_prepare_upload_partitions", ConversionLane.API_MANAGED, 20, Section3MovementGroup.INITIAL_UPLOAD,
        "prepare uploadable chunks from the source PDF",
        Section3MediatingForm.PAGE_RANGE_PARTITION,
        "API page limits and old chapter/page chunk habits overlap",
        "api_upload_workflow.chunk_from_upload_row; SECTION3_UPLOAD_PARTITION_FIELDS",
        "upload_manifest.csv and 02_upload_queue remain compatibility surfaces",
        shared_service="partition_planning",
        reused_by_lanes=(ConversionLane.PLANNED_MANUAL,),
        handle_ids=("S3-LH-022", "S3-LH-027", "S3-LH-028", "S3-LH-040", "S3-LH-041"),
        notes_code="partition_plan_carries_prepare_movement",
    ),
    LaneMovementContract(
        "api_accommodate_token_capacity", ConversionLane.API_MANAGED, 30, Section3MovementGroup.INITIAL_UPLOAD,
        "fit selected chunks into available project token capacity",
        Section3MediatingForm.TOKEN_BUDGET_RECORD,
        "tokens, page budgets, and project accounting overlap",
        "api_upload_workflow_policy.allocate_chunks_to_tokens; SECTION3_API_TOKEN_REGISTRY_FIELDS",
        "single-token and token-pool runs need the same accounting surface",
        shared_service="token_recording",
        handle_ids=("S3-LH-027", "S3-LH-031", "S3-LH-040", "S3-LH-041"),
        notes_code="token_record_not_recovery_judgement",
    ),
    LaneMovementContract(
        "api_plan_request_batches", ConversionLane.API_MANAGED, 40, Section3MovementGroup.INITIAL_UPLOAD,
        "group selected chunks into repeatable API request batches",
        Section3MediatingForm.REQUEST_BATCH_PLAN,
        "remote batch limits exist but continuation policy is unsettled",
        "api_upload_workflow_policy.group_assigned_chunks_by_token_into_requests; SECTION3_API_REQUEST_BATCH_PLAN_FIELDS",
        "old batch folders and new allocation plans need the same boundary",
        shared_service="request_batching",
        handle_ids=("S3-LH-026", "S3-LH-027", "S3-LH-040", "S3-LH-041"),
        notes_code="batch_plan_before_submit",
    ),
    LaneMovementContract(
        "api_submit_selected", ConversionLane.API_MANAGED, 50, Section3MovementGroup.INITIAL_UPLOAD,
        "submit selected prepared chunks to the API lane",
        Section3MediatingForm.OPERATION_HANDLE_SEQUENCE,
        "submission spends remote quota and crosses local/remote boundary",
        "api_workflow_operations.ApiWorkflowOperation.SUBMIT_SELECTED",
        "legacy submit commands remain behind a fixed operation handle",
        operation_handles=(ApiWorkflowOperation.SUBMIT_SELECTED,),
        shared_service="api_execution",
        mutation_boundary=ApiMutationLevel.REMOTE_API,
        current_status=Section3MovementStatus.EXPLICIT_CONFIRMATION_REQUIRED,
        handle_ids=("S3-LH-013", "S3-LH-021", "S3-LH-022", "S3-LH-029", "S3-LH-040", "S3-LH-041"),
        notes_code="submit_requires_token_confirmation",
    ),
    LaneMovementContract(
        "api_observe_remote_middle_state", ConversionLane.API_MANAGED, 60, Section3MovementGroup.RECOVERY,
        "observe API state before deciding recovery",
        Section3MediatingForm.API_TASK_STATE_REPORT,
        "task state can be old missing active failed or done without URL",
        "api_recovery_workflow.recommend_api_recovery_workflow; SECTION3_API_TASK_STATE_FIELDS",
        "old task ids and retry_reason_code values are read but not trusted as policy",
        operation_handles=(ApiWorkflowOperation.STATUS, ApiWorkflowOperation.POLL_SELECTED),
        shared_service="state_observation",
        current_status=Section3MovementStatus.REPORT_ONLY,
        handle_ids=("S3-LH-014", "S3-LH-020", "S3-LH-037", "S3-LH-040", "S3-LH-041"),
        notes_code="observe_before_recovery_route",
    ),
    LaneMovementContract(
        "api_acquire_return_artifacts", ConversionLane.API_MANAGED, 70, Section3MovementGroup.RECOVERY,
        "fetch or refetch selected return artifacts",
        Section3MediatingForm.RETURN_ACQUISITION_RECORD,
        "url zip extracted files and bad downloads may describe the same slot",
        "ApiRecoveryWorkflowOption.FETCH_AND_NORMALIZE_SELECTED; REFRESH_DOWNLOADS_SELECTED",
        "api_zip_path/full_zip_url reports remain observations",
        operation_handles=(ApiWorkflowOperation.FETCH_SELECTED, ApiWorkflowOperation.REFETCH_SELECTED),
        shared_service="return_acquisition",
        mutation_boundary=ApiMutationLevel.LOCAL_FILES,
        current_status=Section3MovementStatus.REPORT_ONLY,
        reused_by_lanes=(ConversionLane.PLANNED_MANUAL,),
        handle_ids=("S3-LH-016", "S3-LH-017", "S3-LH-032", "S3-LH-037", "S3-LH-040", "S3-LH-041"),
        notes_code="acquire_before_normalize",
    ),
    LaneMovementContract(
        "api_gate_return_nomenclature", ConversionLane.API_MANAGED, 80, Section3MovementGroup.RECOVERY,
        "derive canonical return/evidence target before rename or adoption",
        Section3MediatingForm.RETURN_NOMENCLATURE_GATE,
        "downloaded retried repartitioned and normalized names may disagree",
        "return_nomenclature_gate.classify_return_nomenclature",
        "legacy aliases are accepted only with explicit gate status",
        shared_service="nomenclature_gate",
        reused_by_lanes=(ConversionLane.PLANNED_MANUAL, ConversionLane.EXTERNAL_ADOPTION),
        handle_ids=("S3-LH-032", "S3-LH-033", "S3-LH-034", "S3-LH-036", "S3-LH-040", "S3-LH-041"),
        notes_code="canonical_target_observed_before_mutation",
    ),
    LaneMovementContract(
        "api_normalize_selected_returns", ConversionLane.API_MANAGED, 90, Section3MovementGroup.RECOVERY,
        "normalize valid selected returns into active evidence packages",
        Section3MediatingForm.NORMALIZATION_CONTRACT,
        "return shape may be api zip extracted folder web client or manual deposit",
        "api_workflow_operations.ApiWorkflowOperation.NORMALIZE_SELECTED; SECTION3_RETURN_OBJECT_FIELDS",
        "legacy normalize commands and unified return-object rows must converge",
        operation_handles=(ApiWorkflowOperation.NORMALIZE_SELECTED,),
        shared_service="normalization",
        mutation_boundary=ApiMutationLevel.LOCAL_FILES,
        current_status=Section3MovementStatus.LEGACY_COMPATIBLE,
        reused_by_lanes=(ConversionLane.PLANNED_MANUAL, ConversionLane.EXTERNAL_ADOPTION),
        handle_ids=("S3-LH-005", "S3-LH-016", "S3-LH-019", "S3-LH-033", "S3-LH-040", "S3-LH-041"),
        notes_code="normalize_is_shared_after_acquisition",
    ),
    LaneMovementContract(
        "api_prove_return_coverage", ConversionLane.API_MANAGED, 100, Section3MovementGroup.BACKGROUND_SHARED,
        "prove whether the slot is satisfied",
        Section3MediatingForm.COVERAGE_PROOF_REPORT,
        "coverage may look complete in one report but partial in raw evidence",
        "coverage_state.classify_page_coverage; SECTION3_UPLOAD_COVERAGE_FIELDS",
        "old upload coverage rows remain the input surface for dry-run preview",
        operation_handles=(ApiWorkflowOperation.STATUS,),
        shared_service="coverage_interface",
        reused_by_lanes=(ConversionLane.PLANNED_MANUAL, ConversionLane.EXTERNAL_ADOPTION),
        handle_ids=("S3-LH-011", "S3-LH-012", "S3-LH-037", "S3-LH-040", "S3-LH-041"),
        notes_code="coverage_proof_closes_movement_loop",
    ),
    LaneMovementContract(
        "api_steward_evidence_packages", ConversionLane.API_MANAGED, 110, Section3MovementGroup.BACKGROUND_SHARED,
        "preserve evidence aliases and duplicates without destructive cleanup",
        Section3MediatingForm.EVIDENCE_PACKAGE_CONTRACT,
        "duplicate cleanup and legacy adoption can erase provenance",
        "evidence_manifest; image_evidence_inventory; active evidence layout",
        "old evidence folders stay accepted until a tested migration/apply patch",
        shared_service="evidence_stewardship",
        mutation_boundary=ApiMutationLevel.LOCAL_FILES,
        current_status=Section3MovementStatus.POLICY_MISSING,
        reused_by_lanes=(ConversionLane.PLANNED_MANUAL, ConversionLane.EXTERNAL_ADOPTION),
        handle_ids=("S3-LH-005", "S3-LH-019", "S3-LH-024", "S3-LH-033", "S3-LH-035", "S3-LH-040", "S3-LH-041"),
        notes_code="evidence_cleanup_is_danger_zone",
    ),
    LaneMovementContract(
        "api_steward_reports", ConversionLane.API_MANAGED, 120, Section3MovementGroup.BACKGROUND_SHARED,
        "create update or remove reports only through visible registry surfaces",
        Section3MediatingForm.REPORT_REGISTRY_CONTRACT,
        "reports may become stale duplicated or mistaken for identity authority",
        "section3_write_report_registry; SECTION3_*_FIELDS constants",
        "legacy reports are observations not final identity authority",
        operation_handles=(ApiWorkflowOperation.STATUS,),
        shared_service="report_stewardship",
        current_status=Section3MovementStatus.REPORT_ONLY,
        reused_by_lanes=(ConversionLane.PLANNED_MANUAL, ConversionLane.EXTERNAL_ADOPTION),
        handle_ids=("S3-LH-007", "S3-LH-030", "S3-LH-037", "S3-LH-040", "S3-LH-041"),
        notes_code="reports_are_registry_surfaces_not_identity",
    ),
    LaneMovementContract(
        "manual_prepare_expected_slots", ConversionLane.PLANNED_MANUAL, 210, Section3MovementGroup.MANUAL_LANE_BRIDGE,
        "prepare expected manual conversion slots from the same partition surface",
        Section3MediatingForm.PAGE_RANGE_PARTITION,
        "human conversion still needs the project to know expected page slots",
        "api_upload_workflow.upload_lane_contract_rows; upload_manifest.csv",
        "manual work may reuse planned chunks without API task ids",
        shared_service="partition_planning",
        reused_by_lanes=(ConversionLane.API_MANAGED,),
        handle_ids=("S3-LH-010", "S3-LH-019", "S3-LH-028", "S3-LH-040", "S3-LH-041"),
        notes_code="manual_reuses_partition_not_token_state",
    ),
    LaneMovementContract(
        "manual_deposit_or_observe_return", ConversionLane.PLANNED_MANUAL, 220, Section3MovementGroup.MANUAL_LANE_BRIDGE,
        "observe a human-deposited return before normalization",
        Section3MediatingForm.RETURN_ACQUISITION_RECORD,
        "middle conversion state lives outside the app until a return is deposited",
        "coverage_state.classify_manual_acquisition_state; return object ingestion",
        "client web raw return folders remain deposit surfaces",
        shared_service="return_acquisition",
        handle_ids=("S3-LH-019", "S3-LH-028", "S3-LH-033", "S3-LH-040", "S3-LH-041"),
        notes_code="manual_middle_state_owner_is_human",
    ),
    LaneMovementContract(
        "manual_normalize_and_prove", ConversionLane.PLANNED_MANUAL, 230, Section3MovementGroup.MANUAL_LANE_BRIDGE,
        "normalize deposited manual returns and prove coverage",
        Section3MediatingForm.NORMALIZATION_CONTRACT,
        "manual returns vary in shape but must converge before Section 4/5",
        "ApiWorkflowOperation.NORMALIZE_SELECTED; SECTION3_RETURN_OBJECT_FIELDS; coverage_state",
        "manual returns share evidence package and coverage proof surfaces with API returns",
        operation_handles=(ApiWorkflowOperation.NORMALIZE_SELECTED, ApiWorkflowOperation.STATUS),
        shared_service="normalization;coverage_interface",
        mutation_boundary=ApiMutationLevel.LOCAL_FILES,
        current_status=Section3MovementStatus.LEGACY_COMPATIBLE,
        reused_by_lanes=(ConversionLane.API_MANAGED, ConversionLane.EXTERNAL_ADOPTION),
        handle_ids=("S3-LH-019", "S3-LH-028", "S3-LH-033", "S3-LH-040", "S3-LH-041"),
        notes_code="manual_lane_reuses_after_return_deposit",
    ),
    LaneMovementContract(
        "external_hold_orphan_adoption", ConversionLane.EXTERNAL_ADOPTION, 310, Section3MovementGroup.ORPHAN_ADOPTION,
        "hold orphan/ad-hoc returns behind an adoption alias record",
        Section3MediatingForm.ADOPTION_ALIAS_RECORD,
        "loose returns duplicate files and old evidence may be useful but unsafe",
        "future adoption alias ledger; return_nomenclature_gate.classify_return_nomenclature",
        "adopt-returns and register-normalized exist but broad adoption policy is not settled",
        shared_service="legacy_adoption",
        current_status=Section3MovementStatus.POSTPONED,
        reused_by_lanes=(ConversionLane.API_MANAGED, ConversionLane.PLANNED_MANUAL),
        handle_ids=("S3-LH-024", "S3-LH-028", "S3-LH-032", "S3-LH-036", "S3-LH-040", "S3-LH-041"),
        notes_code="orphan_adoption_lane_reserved_not_active",
    ),
)


def mediating_form_contract_rows() -> list[dict[str, str]]:
    return [MEDIATING_FORM_CONTRACTS[form].as_report_row() for form in Section3MediatingForm]


def lane_movement_contracts(
    lane: ConversionLane | str | None = None,
    *,
    include_postponed: bool = True,
) -> tuple[LaneMovementContract, ...]:
    lane_value = _normalize_lane(lane)
    rows = LANE_MOVEMENT_CONTRACTS
    if lane_value is not None:
        rows = tuple(row for row in rows if row.lane == lane_value)
    if not include_postponed:
        rows = tuple(row for row in rows if row.current_status != Section3MovementStatus.POSTPONED)
    return tuple(sorted(rows, key=lambda row: (row.lane.value, row.sequence_order, row.movement_id)))


def lane_movement_contract_rows(
    lane: ConversionLane | str | None = None,
    *,
    include_postponed: bool = True,
    pipeline_version: str = "",
    generated_at: str = "",
) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for contract in lane_movement_contracts(lane, include_postponed=include_postponed):
        row = contract.as_report_row()
        row["pipeline_version"] = pipeline_version
        row["generated_at"] = generated_at
        out.append(row)
    return out


def movements_for_operation(operation: ApiWorkflowOperation | str) -> tuple[LaneMovementContract, ...]:
    normalized = _normalize_operation(operation)
    return tuple(row for row in LANE_MOVEMENT_CONTRACTS if normalized in row.operation_handles)


def movement_ids_for_operations(operations: Sequence[ApiWorkflowOperation | str] | str) -> tuple[str, ...]:
    if isinstance(operations, str):
        items: Sequence[ApiWorkflowOperation | str] = [part.strip() for part in operations.replace("|", ";").split(";") if part.strip()]
    else:
        items = operations
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        for movement in movements_for_operation(item):
            if movement.movement_id not in seen:
                seen.add(movement.movement_id)
                out.append(movement.movement_id)
    return tuple(out)


def lane_service_rows() -> list[dict[str, str]]:
    grouped: dict[str, dict[str, set[str]]] = {}
    for contract in LANE_MOVEMENT_CONTRACTS:
        for service in [part.strip() for part in contract.shared_service.split(";") if part.strip()]:
            item = grouped.setdefault(service, {"lanes": set(), "movements": set(), "forms": set(), "handles": set()})
            item["lanes"].add(contract.lane.value)
            item["movements"].add(contract.movement_id)
            item["forms"].add(contract.stable_mediating_form.value)
            item["handles"].update(contract.handle_ids)
    return [
        {
            "schema_version": LANE_MEDIATION_SCHEMA_VERSION,
            "shared_service": service,
            "lanes": ";".join(sorted(item["lanes"])),
            "movement_ids": ";".join(sorted(item["movements"])),
            "mediating_forms": ";".join(sorted(item["forms"])),
            "handle_ids": ";".join(sorted(item["handles"])),
            "notes_code": "shared_service_surface",
        }
        for service, item in sorted(grouped.items())
    ]
