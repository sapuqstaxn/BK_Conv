"""Section 3 report schema constants.

Architecture.3 extracts field lists only. Report-writing behavior remains in the
legacy compatibility surface until later architecture steps.
"""

SECTION3_RETURN_OBJECT_SCHEMA_VERSION = "section3.return_object.v1"

SECTION3_UPLOAD_COVERAGE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "chunk_id", "upload_index", "page_start", "page_end", "quality",
    "expected_pdf_suffix", "upload_pdf_status", "upload_pdf_suffix", "upload_scope_status",
    "current_return_status", "best_source_adapter",
    "return_shape", "markdown_status", "json_status", "debug_pdf_status",
    "image_status", "normalized_status", "evidence_status",
    "api_task_status", "api_result_url_status", "api_zip_status", "api_zip_size_bytes",
    "api_zip_member_count", "api_zip_required_files_status", "api_zip_error_code",
    "retry_status", "retry_reason_code", "recommended_action", "exception_count",
]

SECTION3_UPLOAD_SCOPE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "upload_manifest_rows", "upload_pdf_available", "upload_pdf_missing",
    "upload_pdf_unknown", "upload_scope_status",
]

SECTION3_REUPLOAD_QUEUE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "chunk_id", "upload_index", "page_start", "page_end", "quality",
    "upload_pdf_status", "preferred_route", "reason_code", "last_source_adapter", "last_status",
    "attempt_count", "recommended_command", "notes_code",
]

SECTION3_RETURN_GROUP_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "return_group_id", "source_group", "source_adapter", "artifact_mode",
    "identity_match_status", "chunk_count", "file_count", "total_bytes",
    "status", "notes_code",
]

SECTION3_RETURN_OBJECT_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "chunk_id", "upload_index", "source_adapters_seen", "selected_source_adapter",
    "return_completeness", "return_shape", "markdown_status", "json_status",
    "debug_pdf_status", "image_status", "api_zip_status", "api_zip_required_files_status",
    "adoption_status", "retry_status",
    "retry_reason_code", "selected_observation_count",
]

SECTION3_EXCEPTION_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "exception_id", "project_id", "chunk_id", "phase", "severity",
    "item_kind", "location_group", "relative_path", "reason_code",
    "observed_value", "expected_value", "action_required", "status",
]

SECTION3_API_ARTIFACT_AUDIT_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "project_id", "chunk_id", "upload_index", "api_batch_id", "api_task_id", "data_id",
    "api_task_status", "api_result_url_status", "zip_path_group", "zip_path_suffix",
    "extract_path_group", "extract_path_suffix", "zip_status", "zip_size_bytes",
    "zip_member_count", "required_markdown_found", "required_json_count",
    "required_debug_pdf_count", "required_image_count", "required_files_status",
    "artifact_status", "exception_code", "notes_code",
]

SECTION3_PARTITION_PROFILE_SCHEMA_VERSION = "section3.partition_profile.v1"
SECTION3_UPLOAD_PARTITION_PLAN_SCHEMA_VERSION = "section3.upload_partition_plan.v1"
SECTION3_API_CAMPAIGN_SCHEMA_VERSION = "section3.api_campaign_plan.v1"

SECTION3_UPLOAD_PARTITION_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "partition_id", "chunk_id", "source_pdf", "source_page_start", "source_page_end",
    "page_count", "quality_tier", "target_pages_per_chunk", "max_pages_per_chunk",
    "pdf_output_suffix", "pdf_exists", "pdf_size_bytes", "partition_reason",
    "section2_start_unit_id", "section2_end_unit_id", "crosses_section2_boundary",
    "nearest_section2_boundary", "risk_status", "risk_reason_code", "status",
]

SECTION3_UPLOAD_PARTITION_RISK_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "risk_group_id", "risk_status", "risk_reason_code", "chunk_count", "total_pages",
    "largest_chunk_pages", "largest_chunk_id", "total_pdf_bytes", "affected_chunk_ids",
    "recommended_fix",
]

SECTION3_API_TOKEN_REGISTRY_FIELDS = [
    "schema_version", "pipeline_version", "created_at",
    "token_alias", "token_source_type", "token_source_label", "enabled",
    "page_budget_default", "file_budget_default", "request_file_limit",
    "run_mode_allowed", "notes_code",
]

SECTION3_API_CAMPAIGN_PLAN_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "campaign_id", "allocation_id", "run_mode", "token_alias", "source_partition_filter",
    "assigned_chunk_count", "assigned_page_count", "assigned_pdf_bytes", "page_budget",
    "file_budget", "request_file_limit", "sequence_order", "parallel_group_id",
    "plan_status", "overflow_policy", "notes_code",
]

SECTION3_TOKEN_CHUNK_ASSIGNMENT_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "campaign_id", "allocation_id", "token_alias", "chunk_id",
    "source_page_start", "source_page_end", "page_count", "pdf_size_bytes",
    "assignment_order", "assignment_status", "reason_code",
]

SECTION3_API_REQUEST_BATCH_PLAN_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "campaign_id", "allocation_id", "request_batch_id", "token_alias",
    "run_mode", "sequence_order", "parallel_group_id", "chunk_count", "total_pages",
    "total_pdf_bytes", "largest_chunk_pages", "largest_chunk_id", "request_file_limit",
    "target_pages_per_api_batch", "batch_risk_status", "batch_status", "notes_code",
]

SECTION3_API_REQUEST_BATCH_CHUNK_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "campaign_id", "allocation_id", "request_batch_id", "token_alias",
    "chunk_id", "page_count", "pdf_size_bytes", "position_in_request",
    "submit_status", "task_id", "data_id",
]

SECTION3_API_TASK_STATE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "chunk_id", "attempt_id", "campaign_id", "allocation_id", "request_batch_id",
    "token_alias", "task_id", "batch_id", "data_id", "api_state", "api_err_code",
    "api_err_msg", "progress_extracted_pages", "progress_total_pages",
    "full_zip_url_status", "markdown_url_status", "last_polled_at", "task_state_status",
]

SECTION3_API_PAGE_COVERAGE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "chunk_id", "source_page_start", "source_page_end", "expected_page_count",
    "observed_page_count", "observed_page_start", "observed_page_end",
    "coverage_method", "coverage_status", "missing_page_count_estimate",
    "evidence_source", "notes_code",
]

SECTION3_API_RECOVERY_CLASS_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "chunk_id", "attempt_id", "token_alias", "page_count", "pdf_exists",
    "api_state", "artifact_status", "zip_status", "coverage_status",
    "normalized_status", "recovery_class", "recovery_priority", "next_action",
    "auto_action_allowed", "reason_code",
]


SECTION3_API_RECOVERY_WORKFLOW_PREVIEW_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "preview_row_id", "profile_name", "profile_version", "profile_status",
    "profile_mode", "state_decision_authority",
    "project_id", "chunk_id", "upload_index", "selector_hint", "lane",
    "source_page_start", "source_page_end",
    "current_return_status", "api_state", "artifact_state", "coverage_state",
    "normalization_state",
    "workflow_option", "operations", "primary_operation", "automation_gate",
    "automation_allowed_by_contract", "preview_action_status",
    "preview_mutation_allowed", "preview_token_spend_allowed",
    "nomenclature_state", "nomenclature_gate", "expected_canonical_stem",
    "reason_code", "legacy_reason_code", "handles", "profile_handles", "notes",
]

SECTION3_API_RECOVERY_WORKFLOW_PREVIEW_SUMMARY_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "profile_name", "summary_key", "summary_value", "row_count", "notes",
]

SECTION3_API_LANE_PRACTICE_SCHEMA_VERSION = "section3.api_lane_practice.v1"

SECTION3_API_LANE_PRACTICE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "practice_row_id", "preview_row_id", "profile_name",
    "project_id", "chunk_id", "upload_index", "selector_hint", "lane",
    "practice_mode", "confidence",
    "workflow_option", "operations", "primary_operation",
    "movement_ids", "mediating_forms_present", "mediating_forms_missing",
    "state_source", "observed_state",
    "failure_pattern_code", "success_pattern_code", "obstruction_context",
    "next_safe_action", "next_debugging_question",
    "automation_gate", "preview_action_status", "nomenclature_gate",
    "mutation_allowed", "token_spend_allowed", "manual_review_required",
    "handles", "notes_code",
]

SECTION3_API_LANE_PRACTICE_SUMMARY_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "summary_key", "summary_value", "row_count", "notes",
]

SECTION3_API_LANE_DEBUG_QUESTION_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "practice_row_id", "preview_row_id", "project_id", "chunk_id",
    "question_code", "question", "blocking_field",
    "suggested_observation_surface", "handles",
]


SECTION3_RETURN_STEWARDSHIP_SCHEMA_VERSION = "section3.return_stewardship.v1"

SECTION3_RETURN_STEWARDSHIP_MAP_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "stewardship_row_id", "project_id", "chunk_id", "upload_index", "lane",
    "registered_scope", "registered_status",
    "current_return_status", "upload_pdf_status", "return_shape",
    "normalized_status", "evidence_status",
    "recommended_action", "retry_status", "retry_reason_code",
    "stewardship_surface", "coverage_boundary", "coverage_note",
    "normalization_boundary", "evidence_boundary", "old_report_boundary",
    "practice_row_id", "practice_mode", "practice_confidence", "practice_pattern_code",
    "patch_corridor_state", "patch_candidate_type", "target_report_or_form",
    "proposed_reentry_chain", "evidence_required", "danger_level",
    "manual_confirmation_required", "mutation_allowed", "token_spend_allowed",
    "apply_allowed", "external_orphan_policy", "handles", "notes_code",
]

SECTION3_REGISTERED_RETURN_COVERAGE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "project_id", "chunk_id", "upload_index", "registered_status",
    "current_return_status", "upload_pdf_status",
    "coverage_boundary", "normalization_boundary", "evidence_boundary",
    "patch_candidate_type", "proposed_reentry_chain", "handles", "notes_code",
]

SECTION3_PATCH_CORRIDOR_CANDIDATE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "patch_candidate_id", "stewardship_row_id",
    "project_id", "chunk_id", "upload_index",
    "patch_corridor_state", "patch_candidate_type", "target_report_or_form",
    "current_obstruction", "proposed_reentry_chain", "evidence_required",
    "danger_level", "manual_confirmation_required",
    "mutation_allowed", "token_spend_allowed", "apply_allowed",
    "rehearsal_feedback_target", "handles", "notes_code",
]

SECTION3_MANUAL_RETURN_DEPOSIT_CANDIDATE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "deposit_candidate_id", "project_id", "chunk_id", "upload_index",
    "registered_status", "current_return_status",
    "expected_chunk_identity", "expected_deposit_surface", "evidence_required",
    "proposed_reentry_chain", "danger_level", "manual_confirmation_required",
    "mutation_allowed", "token_spend_allowed", "apply_allowed",
    "handles", "notes_code",
]

SECTION3_EXTERNAL_ORPHAN_ADOPTION_DEFERRED_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "deferred_row_id", "project_id",
    "source_group", "source_adapter", "artifact_mode", "identity_match_status",
    "status", "chunk_count", "file_count", "total_bytes",
    "deferred_reason", "adoption_boundary", "required_future_forms",
    "mutation_allowed", "token_spend_allowed", "apply_allowed",
    "handles", "notes_code",
]

SECTION3_RETURN_STEWARDSHIP_SUMMARY_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "summary_key", "summary_value", "row_count", "notes",
]


RETURN_COVERAGE_NORMALIZATION_PRACTICE_SCHEMA_VERSION = (
    "section3.return_coverage_normalization_practice.v1"
)

SECTION3_RETURN_COVERAGE_NORMALIZATION_PRACTICE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "return_practice_row_id", "project_id", "chunk_id", "upload_index", "lane",
    "practice_mode", "confidence", "registered_status", "current_return_status",
    "return_shape", "artifact_claim", "artifact_proof_basis",
    "page_coverage_claim", "expected_page_count", "observed_page_count",
    "page_coverage_proof_basis", "coverage_proof_state", "coverage_proof_basis",
    "coverage_proof_gap", "normalization_practice_state",
    "normalization_input_contract", "normalization_output_contract",
    "manual_deposit_candidate_id", "manual_deposit_evidence_status",
    "patch_candidate_id", "patch_candidate_type", "contradiction_codes",
    "success_pattern_code", "failure_pattern_code", "next_rehearsal_step",
    "next_debugging_question", "rehearsal_feedback_target",
    "logic_fix_feedback_target", "manual_confirmation_required",
    "staging_allowed", "mutation_allowed", "token_spend_allowed", "apply_allowed",
    "handles", "notes_code",
]

SECTION3_RETURN_COVERAGE_PROOF_PRACTICE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "return_practice_row_id", "project_id", "chunk_id", "upload_index",
    "practice_mode", "confidence", "registered_status", "artifact_claim",
    "page_coverage_claim", "expected_page_count", "observed_page_count",
    "coverage_proof_state", "coverage_proof_basis", "coverage_proof_gap",
    "contradiction_codes", "success_pattern_code", "failure_pattern_code",
    "mutation_allowed", "token_spend_allowed", "apply_allowed",
    "handles", "notes_code",
]

SECTION3_NORMALIZATION_PRACTICE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "return_practice_row_id", "project_id", "chunk_id", "upload_index",
    "practice_mode", "confidence", "artifact_claim",
    "normalization_practice_state", "normalization_input_contract",
    "normalization_output_contract", "manual_deposit_candidate_id",
    "manual_deposit_evidence_status", "patch_candidate_id",
    "patch_candidate_type", "next_rehearsal_step",
    "manual_confirmation_required", "staging_allowed", "mutation_allowed",
    "token_spend_allowed", "apply_allowed", "handles", "notes_code",
]

SECTION3_RETURN_PRACTICE_DEBUG_QUESTION_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "debug_row_id", "return_practice_row_id", "project_id", "chunk_id",
    "confidence", "coverage_proof_state", "normalization_practice_state",
    "contradiction_codes", "next_debugging_question", "evidence_to_inspect",
    "mutation_allowed", "apply_allowed", "handles", "notes_code",
]

SECTION3_RETURN_PRACTICE_SUMMARY_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "summary_key", "summary_value", "row_count", "notes",
]

SECTION3_API_RUN_PREVIEW_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "preview_id", "run_scope", "run_mode", "token_alias", "candidate_chunk_count",
    "candidate_page_count", "candidate_pdf_bytes", "request_batch_count",
    "largest_chunk_pages", "largest_chunk_id", "download_refetch_count",
    "same_chunk_retry_count", "split_required_count", "normalize_pending_count",
    "blocked_count", "will_submit_count", "will_refetch_count", "will_normalize_count",
    "requires_manual_review_count", "status",
]

SECTION3_LANE_MEDIATION_MAP_SCHEMA_VERSION = "section3.lane_mediation_map.v1"

SECTION3_LANE_MEDIATION_MAP_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "lane", "sequence_order", "movement_id", "movement_group", "practice_label",
    "stable_mediating_form", "obstruction_context", "repeatable_code_surface",
    "operation_handles", "shared_service", "mutation_boundary", "current_status",
    "old_practice_overlap", "variable_practice_note", "reused_by_lanes",
    "handle_ids", "notes_code",
]

SECTION3_MEDIATING_FORM_FIELDS = [
    "schema_version", "form_id", "label", "carries_movement_by",
    "stable_under_obstruction", "variable_practice_note", "handle_ids",
]

SECTION3_LANE_SERVICE_FIELDS = [
    "schema_version", "shared_service", "lanes", "movement_ids",
    "mediating_forms", "handle_ids", "notes_code",
]

EVIDENCE_REPORT_RISK_SCHEMA_VERSION = "section3.evidence_report_risk_register.v1"

SECTION3_EVIDENCE_RISK_REGISTER_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "evidence_row_id", "project_id", "chunk_id",
    "artifact_path", "artifact_name", "artifact_type", "evidence_role",
    "source_surface", "source_workflow", "file_count", "total_bytes",
    "content_fingerprint", "fingerprint_status", "manifest_path", "manifest_status",
    "coverage_role", "normalization_role", "report_dependencies",
    "stewardship_state", "duplicate_classification", "conflict_state",
    "retention_value", "regenerable_state", "mutation_danger", "review_required",
    "cleanup_allowed", "mutation_allowed", "apply_allowed", "handles", "notes_code",
]

SECTION3_EVIDENCE_RELATIONSHIP_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "relationship_id", "project_id", "chunk_id",
    "left_evidence_row_id", "left_path", "right_evidence_row_id", "right_path",
    "relationship_type", "content_match", "evidence_role_match", "authority_state",
    "review_required", "cleanup_allowed", "mutation_allowed", "apply_allowed",
    "handles", "notes_code",
]

SECTION3_REPORT_LINEAGE_REGISTER_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "report_row_id", "project_id", "report_path", "report_name",
    "producer_command", "producer_version", "input_surfaces", "missing_input_surfaces",
    "downstream_consumers", "registry_status", "freshness_state", "row_count",
    "content_fingerprint", "path_reference_count", "missing_path_reference_count",
    "legacy_source_reference_count", "lineage_state", "supersedes", "superseded_by",
    "information_equivalence", "regenerable_state", "retention_value",
    "conflict_state", "mutation_danger", "review_required", "cleanup_allowed",
    "mutation_allowed", "apply_allowed", "handles", "notes_code",
]

SECTION3_REPORT_CONFLICT_REGISTER_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "conflict_id", "report_row_id", "project_id", "report_path", "report_name",
    "conflict_type", "conflict_basis", "authority_question", "patch_candidate_type",
    "rehearsal_feedback_target", "logic_fix_feedback_target", "review_required",
    "cleanup_allowed", "mutation_allowed", "apply_allowed", "handles", "notes_code",
]

SECTION3_CLEANUP_RISK_CANDIDATE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "cleanup_candidate_id", "subject_kind", "subject_id", "project_id", "chunk_id",
    "subject_path", "classification", "cleanup_risk_state", "prerequisite_proof",
    "recommended_next_step", "candidate_state", "cleanup_allowed",
    "mutation_allowed", "apply_allowed", "handles", "notes_code",
]

SECTION3_EVIDENCE_REPORT_RISK_SUMMARY_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "summary_key", "summary_value", "row_count", "notes",
]



PATCH_STAGING_SCHEMA_VERSION = "section3.patch_staging.v1"

SECTION3_PATCH_STAGE_EVENT_FIELDS = [
    "schema_version", "pipeline_version", "recorded_at",
    "stage_event_id", "stage_id", "event_type", "project_id",
    "candidate_source", "candidate_id", "candidate_fingerprint",
    "patch_type", "chunk_id", "upload_index", "target_surface",
    "target_field", "observed_value", "proposed_value", "rollback_value",
    "source_reference_kind", "source_reference", "source_reference_hash",
    "source_fingerprint", "source_fingerprint_status",
    "reason_code", "reason_note", "requested_by", "confirmation_state",
    "previous_stage_state", "resulting_stage_state",
    "ledger_write_allowed", "project_state_mutation_allowed",
    "token_spend_allowed", "apply_allowed", "handles", "notes_code",
]

SECTION3_PATCH_STAGING_REGISTER_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "stage_id", "project_id", "candidate_source", "candidate_id",
    "patch_type", "chunk_id", "upload_index", "stage_state",
    "validation_state", "blocking_codes",
    "candidate_recorded_fingerprint", "candidate_current_fingerprint",
    "source_validation_state", "target_surface", "target_field",
    "observed_value", "proposed_value", "rollback_value",
    "source_reference_kind", "source_reference", "source_reference_hash",
    "source_recorded_fingerprint", "source_recorded_status",
    "source_current_fingerprint", "reason_code", "reason_note",
    "requested_by", "staged_at", "last_event_at",
    "proposed_reentry_chain", "rollback_plan",
    "manual_confirmation_required", "ledger_write_allowed",
    "project_state_mutation_allowed", "token_spend_allowed",
    "apply_allowed", "review_required", "handles", "notes_code",
]

SECTION3_PATCH_STAGE_VALIDATION_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "validation_id", "stage_id", "project_id", "candidate_id",
    "patch_type", "chunk_id", "stage_state", "validation_state",
    "blocking_codes", "candidate_snapshot_state", "source_snapshot_state",
    "rollback_contract_state", "next_review_step",
    "rehearsal_feedback_target", "logic_fix_feedback_target",
    "project_state_mutation_allowed", "apply_allowed", "handles", "notes_code",
]

SECTION3_PATCH_REENTRY_PREVIEW_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "reentry_preview_id", "stage_id", "project_id", "candidate_id",
    "patch_type", "chunk_id", "stage_state", "validation_state",
    "future_apply_family", "future_apply_command", "preconditions",
    "proposed_reentry_chain", "rollback_plan",
    "manual_confirmation_required", "project_state_mutation_allowed",
    "token_spend_allowed", "apply_allowed", "handles", "notes_code",
]

SECTION3_PATCH_STAGING_SUMMARY_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "summary_key", "summary_value", "row_count", "notes",
]


STEWARDSHIP_TRANSITION_PREVIEW_SCHEMA_VERSION = (
    "section3.stewardship_transition_preview.v1"
)

SECTION3_STEWARDSHIP_TRANSITION_PREVIEW_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "proposal_id", "subject_ref", "subject_kind",
    "registered_project_ref", "registered_chunk_ref", "current_role",
    "movement_family", "movement_code",
    "visibility_effect", "authority_effect", "evidence_effect",
    "workflow_reentry_effect", "location_effect", "material_effect",
    "supporting_ground_codes", "supporting_source_refs", "blocking_codes",
    "preservation_obligations", "requires_human_or_assistant_judgment",
    "required_judgment_code", "judgment_question", "reversibility_class",
    "proposal_basis_fingerprint", "drift_state", "preview_state",
    "stage_family_supported", "mutation_allowed", "token_spend_allowed",
    "apply_allowed", "handles", "notes_code",
]

SECTION3_STEWARDSHIP_TRANSITION_DEBUG_QUESTION_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "debug_row_id", "subject_ref", "subject_kind",
    "registered_project_ref", "registered_chunk_ref", "current_role",
    "question_code", "question", "supporting_source_refs", "blocking_codes",
    "unresolved_relation", "suggested_inspection", "proposal_basis_fingerprint",
    "mutation_allowed", "token_spend_allowed", "apply_allowed",
    "handles", "notes_code",
]

SECTION3_STEWARDSHIP_TRANSITION_SUMMARY_FIELDS = [
    "schema_version", "pipeline_version", "generated_at",
    "summary_key", "summary_value", "row_count", "notes",
]
