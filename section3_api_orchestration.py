#!/usr/bin/env python3
"""Section 3 MinerU API orchestration helpers.

This compatibility module repairs the pre-3.4.8.9 partial install and remains
network-free. Raw token values are never stored here.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import re
from typing import Any, Iterable


TOKEN_POOL_FIELDS = [
    "schema_version", "pipeline_version", "created_at", "token_alias",
    "token_env", "token_label", "enabled", "page_limit",
    "page_budget_this_run", "tracked_pages_used", "effective_page_budget",
    "estimated_remaining_pages", "expires_on", "notes_code",
]

PAGE_RANGE_HANDLE_FIELDS = [
    "schema_version", "pipeline_version", "generated_at", "chunk_id",
    "expected_pdf_name", "pdf_path", "source_text", "page_range_handle",
    "handle_page_start", "handle_page_end", "handle_page_count",
    "manifest_page_start", "manifest_page_end", "manifest_page_count",
    "handle_status", "notes_code",
]

API_REFETCH_PLAN_FIELDS = [
    "schema_version", "pipeline_version", "generated_at", "chunk_id",
    "page_count", "recovery_class", "reason_code",
    "previous_failed_refetch_attempts", "selected_for_refetch",
    "refetch_batch_id", "refetch_order", "refetch_policy", "next_action",
    "manual_review_required", "notes_code",
]

PAGE_RANGE_RE = re.compile(r"(?<![A-Za-z0-9])p(?P<start>\d{4})-p(?P<end>\d{4})(?!\d)")


def safe_int(value: Any, default: int = 0) -> int:
    try:
        text = str(value).strip()
        if not text:
            return default
        return int(float(text))
    except Exception:
        return default


def parse_bool(value: Any, default: bool = False) -> bool:
    text = str(value).strip().lower()
    if not text:
        return default
    if text in {"1", "true", "yes", "y", "enabled", "on"}:
        return True
    if text in {"0", "false", "no", "n", "disabled", "off"}:
        return False
    return default


def clean_alias(value: Any, fallback: str = "token") -> str:
    text = str(value or "").strip()
    text = re.sub(r"\.pdf$", "", text, flags=re.IGNORECASE)
    text = text.replace(" ", "_")
    text = re.sub(r"[^A-Za-z0-9._=-]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("._- ")
    return text or fallback


def first_nonempty(row: dict[str, Any], keys: Iterable[str], default: str = "") -> str:
    for key in keys:
        value = str(row.get(key, "") or "").strip()
        if value:
            return value
    return default


def extract_page_range_handle(text: str) -> dict[str, Any]:
    source = str(text or "")
    match = PAGE_RANGE_RE.search(source)
    if not match:
        return {"page_range_handle": "", "page_start": "", "page_end": "", "page_count": "", "status": "missing"}

    start = safe_int(match.group("start"), 0)
    end = safe_int(match.group("end"), 0)
    if not start or not end or end < start:
        return {
            "page_range_handle": match.group(0),
            "page_start": match.group("start"),
            "page_end": match.group("end"),
            "page_count": "",
            "status": "invalid_range",
        }

    return {
        "page_range_handle": match.group(0),
        "page_start": start,
        "page_end": end,
        "page_count": end - start + 1,
        "status": "ok",
    }


def selected_page_count(row: dict[str, Any]) -> int:
    for key in ("page_count", "expected_page_count"):
        pages = safe_int(row.get(key), 0)
        if pages:
            return pages

    start = safe_int(first_nonempty(row, ("pdf_start", "source_page_start", "page_start")), 0)
    end = safe_int(first_nonempty(row, ("pdf_end", "source_page_end", "page_end")), 0)
    if start and end >= start:
        return end - start + 1

    handle = extract_page_range_handle(" ".join(str(row.get(key, "") or "") for key in ("chunk_id", "expected_pdf_name", "file_name", "pdf_path")))
    return safe_int(handle.get("page_count"), 0)


def chunk_identifier(row: dict[str, Any], fallback: str = "") -> str:
    for key in ("chunk_id", "data_id", "expected_pdf_name", "file_name"):
        value = str(row.get(key, "") or "").strip()
        if value:
            if key in {"expected_pdf_name", "file_name"}:
                value = re.sub(r"\.[Pp][Dd][Ff]$", "", value)
            return value
    return fallback


@dataclass(frozen=True)
class TokenPoolItem:
    token_alias: str
    token_env: str
    token_label: str
    enabled: bool
    page_limit: int
    page_budget_this_run: int
    tracked_pages_used: int
    effective_page_budget: int | None
    estimated_remaining_pages: int | None
    expires_on: str = ""
    notes_code: str = ""

    def as_report_row(self, *, schema_version: str, pipeline_version: str, created_at: str) -> dict[str, Any]:
        return {
            "schema_version": schema_version,
            "pipeline_version": pipeline_version,
            "created_at": created_at,
            "token_alias": self.token_alias,
            "token_env": self.token_env,
            "token_label": self.token_label,
            "enabled": "true" if self.enabled else "false",
            "page_limit": self.page_limit,
            "page_budget_this_run": self.page_budget_this_run,
            "tracked_pages_used": self.tracked_pages_used,
            "effective_page_budget": "" if self.effective_page_budget is None else self.effective_page_budget,
            "estimated_remaining_pages": "" if self.estimated_remaining_pages is None else self.estimated_remaining_pages,
            "expires_on": self.expires_on,
            "notes_code": self.notes_code,
        }


def usage_by_token_label(usage_rows: list[dict[str, Any]]) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in usage_rows:
        labels = {str(row.get("token_label", "") or "").strip(), str(row.get("token_env", "") or "").strip()}
        pages = safe_int(row.get("submitted_pages"), 0)
        for label in labels:
            if label:
                out[label] = out.get(label, 0) + pages
    return out


def normalise_token_pool_rows(
    rows: list[dict[str, Any]],
    *,
    usage_rows: list[dict[str, Any]] | None = None,
    default_page_limit: int = 1000,
    zero_budget_disables: bool = True,
) -> list[TokenPoolItem]:
    used_by_label = usage_by_token_label(usage_rows or [])
    tokens: list[TokenPoolItem] = []
    for idx, row in enumerate(rows, start=1):
        alias = clean_alias(first_nonempty(row, ("token_alias", "token_label", "token_env"), f"token_{idx}"), f"token_{idx}")
        token_env = first_nonempty(row, ("token_env", "token_source_label"), "MINERU_API_TOKEN")
        token_label = clean_alias(first_nonempty(row, ("token_label", "token_alias", "token_env"), alias), alias)
        enabled = parse_bool(row.get("enabled", "true"), default=True)
        page_limit = safe_int(first_nonempty(row, ("page_limit", "page_budget_default", "token_page_limit"), str(default_page_limit)), default_page_limit)
        run_budget = safe_int(first_nonempty(row, ("page_budget_this_run", "token_page_budget"), "0"), 0)
        tracked = safe_int(row.get("tracked_pages_used"), used_by_label.get(token_label, used_by_label.get(alias, used_by_label.get(token_env, 0))))

        remaining: int | None = max(0, page_limit - tracked) if page_limit > 0 else None
        notes = str(row.get("notes_code", "") or "").strip()

        if not enabled:
            effective = 0
            notes = notes or "token_disabled"
        elif run_budget <= 0 and zero_budget_disables:
            effective = 0
            notes = notes or "zero_run_budget_disabled"
        elif run_budget > 0 and remaining is not None:
            effective = min(remaining, run_budget)
            notes = notes or "raw_token_not_stored"
        elif run_budget > 0:
            effective = run_budget
            notes = notes or "raw_token_not_stored"
        else:
            effective = remaining
            notes = notes or "raw_token_not_stored"

        tokens.append(TokenPoolItem(
            token_alias=alias,
            token_env=token_env,
            token_label=token_label,
            enabled=enabled,
            page_limit=page_limit,
            page_budget_this_run=run_budget,
            tracked_pages_used=tracked,
            effective_page_budget=effective,
            estimated_remaining_pages=remaining,
            expires_on=str(row.get("expires_on", "") or "").strip(),
            notes_code=notes,
        ))
    return tokens


def single_token_pool_item(
    *,
    token_alias: str,
    token_env: str,
    token_label: str,
    page_limit: int,
    page_budget_this_run: int,
    usage_rows: list[dict[str, Any]] | None = None,
    expires_on: str = "",
) -> TokenPoolItem:
    alias = clean_alias(token_alias or token_label or token_env or "MINERU_API_TOKEN", "MINERU_API_TOKEN")
    env_name = token_env or "MINERU_API_TOKEN"
    label = clean_alias(token_label or alias, alias)
    used = usage_by_token_label(usage_rows or [])
    tracked = used.get(label, used.get(env_name, 0))
    remaining: int | None = max(0, page_limit - tracked) if page_limit > 0 else None
    if page_budget_this_run > 0 and remaining is not None:
        effective: int | None = min(remaining, page_budget_this_run)
    elif page_budget_this_run > 0:
        effective = page_budget_this_run
    else:
        effective = None
    return TokenPoolItem(
        token_alias=alias,
        token_env=env_name,
        token_label=label,
        enabled=True,
        page_limit=page_limit,
        page_budget_this_run=page_budget_this_run,
        tracked_pages_used=tracked,
        effective_page_budget=effective,
        estimated_remaining_pages=remaining,
        expires_on=expires_on,
        notes_code="single_token_runtime_budget_unlimited" if page_budget_this_run <= 0 else "single_token_runtime",
    )


def allocate_chunks_to_tokens(
    chunks: list[dict[str, Any]],
    tokens: list[TokenPoolItem],
    *,
    max_pages_per_file: int = 200,
) -> list[dict[str, Any]]:
    enabled = [token for token in tokens if token.enabled and (token.effective_page_budget is None or token.effective_page_budget > 0)]
    remaining: dict[str, int | None] = {token.token_alias: token.effective_page_budget for token in enabled}
    max_finite_budget = max([budget for budget in remaining.values() if isinstance(budget, int)] or [0])
    rows: list[dict[str, Any]] = []
    order = 1
    token_cursor = 0

    for chunk in chunks:
        pages = max(1, selected_page_count(chunk))
        if pages > max_pages_per_file:
            rows.append({**chunk, "page_count": pages, "assignment_order": "", "token_alias": "", "token_env": "", "token_label": "", "assignment_status": "blocked", "reason_code": "blocked_needs_smaller_partition", "remaining_pages_after_assignment": ""})
            continue

        assigned: TokenPoolItem | None = None
        for offset in range(len(enabled)):
            token = enabled[token_cursor + offset] if token_cursor + offset < len(enabled) else None
            if token is None:
                break
            budget = remaining[token.token_alias]
            if budget is None or pages <= budget:
                assigned = token
                token_cursor = token_cursor + offset
                break

        if assigned is None:
            reason = "blocked_needs_smaller_partition" if max_finite_budget and pages > max_finite_budget else "blocked_no_token_budget"
            rows.append({**chunk, "page_count": pages, "assignment_order": "", "token_alias": "", "token_env": "", "token_label": "", "assignment_status": "blocked", "reason_code": reason, "remaining_pages_after_assignment": ""})
            continue

        budget = remaining[assigned.token_alias]
        after = None if budget is None else max(0, budget - pages)
        remaining[assigned.token_alias] = after
        rows.append({**chunk, "page_count": pages, "assignment_order": order, "token_alias": assigned.token_alias, "token_env": assigned.token_env, "token_label": assigned.token_label, "assignment_status": "assigned", "reason_code": "fits_token_budget", "remaining_pages_after_assignment": "" if after is None else after})
        order += 1
    return rows


def group_assigned_chunks_into_requests(
    assigned_chunks: list[dict[str, Any]],
    *,
    max_files: int = 50,
    target_pages: int = 200,
    max_pages: int = 240,
) -> list[dict[str, Any]]:
    groups: list[dict[str, Any]] = []
    current: list[dict[str, Any]] = []
    current_pages = 0
    for chunk in assigned_chunks:
        pages = max(1, selected_page_count(chunk))
        if current and (len(current) >= max_files or current_pages + pages > max_pages or current_pages >= target_pages):
            groups.append({"chunks": current, "chunk_count": len(current), "total_pages": current_pages})
            current = []
            current_pages = 0
        current.append(chunk)
        current_pages += pages
    if current:
        groups.append({"chunks": current, "chunk_count": len(current), "total_pages": current_pages})
    return groups


def build_page_range_handle_rows(
    upload_rows: list[dict[str, Any]],
    *,
    schema_version: str,
    pipeline_version: str,
    generated_at: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for row in upload_rows:
        source_text = " ".join(str(row.get(key, "") or "") for key in ("chunk_id", "expected_pdf_name", "pdf_path", "file_name"))
        handle = extract_page_range_handle(source_text)
        manifest_start = first_nonempty(row, ("pdf_start", "source_page_start", "page_start"))
        manifest_end = first_nonempty(row, ("pdf_end", "source_page_end", "page_end"))
        manifest_pages = selected_page_count(row)
        status = str(handle.get("status", "missing"))
        if status == "ok" and manifest_start and manifest_end:
            if safe_int(manifest_start) != safe_int(handle.get("page_start")) or safe_int(manifest_end) != safe_int(handle.get("page_end")):
                status = "handle_manifest_mismatch"
        rows.append({
            "schema_version": schema_version,
            "pipeline_version": pipeline_version,
            "generated_at": generated_at,
            "chunk_id": chunk_identifier(row),
            "expected_pdf_name": row.get("expected_pdf_name", ""),
            "pdf_path": row.get("pdf_path", ""),
            "source_text": source_text.strip(),
            "page_range_handle": handle.get("page_range_handle", ""),
            "handle_page_start": handle.get("page_start", ""),
            "handle_page_end": handle.get("page_end", ""),
            "handle_page_count": handle.get("page_count", ""),
            "manifest_page_start": manifest_start,
            "manifest_page_end": manifest_end,
            "manifest_page_count": manifest_pages,
            "handle_status": status,
            "notes_code": "legacy_adoption_handle_only",
        })
    return rows


def count_failed_refetch_attempts(fetch_rows: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in fetch_rows:
        chunk_id = str(row.get("data_id") or row.get("chunk_id") or "").strip()
        if not chunk_id:
            continue
        status = str(row.get("status", "") or "").lower()
        zip_status = str(row.get("zip_status", "") or "").lower()
        artifact = str(row.get("artifact_status", "") or "").lower()
        if status in {"error", "missing_full_md"} or any(token in zip_status for token in ("invalid", "error")) or "invalid" in artifact:
            counts[chunk_id] = counts.get(chunk_id, 0) + 1
    return counts


def build_refetch_plan_rows(
    recovery_rows: list[dict[str, Any]],
    *,
    chunk_page_counts: dict[str, int] | None = None,
    previous_fetch_rows: list[dict[str, Any]] | None = None,
    schema_version: str,
    pipeline_version: str,
    generated_at: str,
    half_candidate_pages: bool = False,
    max_refetch_attempts: int = 2,
) -> list[dict[str, Any]]:
    chunk_page_counts = chunk_page_counts or {}
    failed_counts = count_failed_refetch_attempts(previous_fetch_rows or [])
    candidates = [row for row in recovery_rows if str(row.get("recovery_class", "") or "") == "download_refetch"]
    total_pages = sum(max(1, safe_int(row.get("page_count"), chunk_page_counts.get(str(row.get("chunk_id", "")), 1))) for row in candidates)
    page_target = math.ceil(total_pages / 2) if half_candidate_pages and total_pages > 1 else total_pages

    rows: list[dict[str, Any]] = []
    selected_pages = 0
    refetch_order = 1
    for row in candidates:
        chunk_id = str(row.get("chunk_id", "") or "").strip()
        pages = max(1, safe_int(row.get("page_count"), chunk_page_counts.get(chunk_id, 1)))
        failed_attempts = failed_counts.get(chunk_id, 0)
        manual = "no"
        selected = "yes"
        next_action = "clear_and_refetch_zip"
        notes = "download_transport_recovery"
        if len(candidates) == 1 and failed_attempts >= max_refetch_attempts:
            selected = "no"
            manual = "yes"
            next_action = "manual_download_or_network_review"
            notes = "single_chunk_refetch_failed_max_attempts"
        elif half_candidate_pages and selected_pages >= page_target:
            selected = "no"
            next_action = "defer_to_next_refetch_pass"
            notes = "half_candidate_pages_deferred"
        if selected == "yes":
            selected_pages += pages
            order_value: int | str = refetch_order
            batch_id = "REFETCH001"
            refetch_order += 1
        else:
            order_value = ""
            batch_id = ""
        rows.append({
            "schema_version": schema_version,
            "pipeline_version": pipeline_version,
            "generated_at": generated_at,
            "chunk_id": chunk_id,
            "page_count": pages,
            "recovery_class": row.get("recovery_class", ""),
            "reason_code": row.get("reason_code", ""),
            "previous_failed_refetch_attempts": failed_attempts,
            "selected_for_refetch": selected,
            "refetch_batch_id": batch_id,
            "refetch_order": order_value,
            "refetch_policy": "half_candidate_pages" if half_candidate_pages else "all_candidates",
            "next_action": next_action,
            "manual_review_required": manual,
            "notes_code": notes,
        })
    return rows
