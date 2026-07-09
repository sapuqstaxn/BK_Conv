"""Pure Section 3 API upload workflow policy helpers.

Architecture.9 keeps upload capacity planning separate from recovery/state
judgement. These helpers cover token accommodation and request-batch grouping
only. They are intentionally network-free and mutation-free.

Handle provenance:
- S3-LH-027: token accommodation is upload planning, not recovery judgement.
- S3-LH-028: manual upload can share partition/batch planning without API tokens.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Iterable, Sequence

from .api_upload_workflow import ApiUploadBatchingPolicy, batch_risk_status, selected_page_count


def safe_int(value: Any, default: int = 0) -> int:
    """Parse an integer while preserving legacy tolerance."""
    try:
        text = str(value).strip()
        if not text:
            return default
        return int(float(text))
    except Exception:
        return default


def parse_bool(value: Any, default: bool = False) -> bool:
    """Parse the legacy yes/no/enabled flag vocabulary."""
    text = str(value).strip().lower()
    if not text:
        return default
    if text in {"1", "true", "yes", "y", "enabled", "on"}:
        return True
    if text in {"0", "false", "no", "n", "disabled", "off"}:
        return False
    return default


def clean_alias(value: Any, fallback: str = "token") -> str:
    """Normalize token labels without storing raw token values."""
    text = str(value or "").strip()
    text = re.sub(r"\.pdf$", "", text, flags=re.IGNORECASE)
    text = text.replace(" ", "_")
    text = re.sub(r"[^A-Za-z0-9._=-]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("._- ")
    return text or fallback


def first_nonempty(row: dict[str, Any], keys: Iterable[str], default: str = "") -> str:
    """Return the first non-empty value from a row."""
    for key in keys:
        value = str(row.get(key, "") or "").strip()
        if value:
            return value
    return default


@dataclass(frozen=True)
class TokenPoolItem:
    """Token budget row used for upload planning.

    Raw token values are never stored here.
    """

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
        """Return the existing token-pool report row shape."""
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
    """Sum submitted pages by token label/env alias."""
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
    """Normalize token-pool rows into upload-planning budget items."""
    used_by_label = usage_by_token_label(usage_rows or [])
    tokens: list[TokenPoolItem] = []
    for idx, row in enumerate(rows, start=1):
        alias = clean_alias(first_nonempty(row, ("token_alias", "token_label", "token_env"), f"token_{idx}"), f"token_{idx}")
        token_env = first_nonempty(row, ("token_env", "token_source_label"), "MINERU_API_TOKEN")
        token_label = clean_alias(first_nonempty(row, ("token_label", "token_alias", "token_env"), alias), alias)
        enabled = parse_bool(row.get("enabled", "true"), default=True)
        page_limit = safe_int(
            first_nonempty(row, ("page_limit", "page_budget_default", "token_page_limit"), str(default_page_limit)),
            default_page_limit,
        )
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

        tokens.append(
            TokenPoolItem(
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
            )
        )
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
    """Build a single runtime token budget item for legacy CLI compatibility."""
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


def enabled_token_budget_count(tokens: Sequence[TokenPoolItem]) -> int:
    """Return count of token budgets that can accept pages."""
    return sum(1 for token in tokens if token.enabled and (token.effective_page_budget is None or token.effective_page_budget > 0))


def allocate_chunks_to_tokens(
    chunks: list[dict[str, Any]],
    tokens: list[TokenPoolItem],
    *,
    max_pages_per_file: int = 200,
) -> list[dict[str, Any]]:
    """Assign chunks to token budgets without executing upload."""
    enabled = [token for token in tokens if token.enabled and (token.effective_page_budget is None or token.effective_page_budget > 0)]
    remaining: dict[str, int | None] = {token.token_alias: token.effective_page_budget for token in enabled}
    max_finite_budget = max([budget for budget in remaining.values() if isinstance(budget, int)] or [0])
    rows: list[dict[str, Any]] = []
    order = 1
    token_cursor = 0

    for chunk in chunks:
        pages = max(1, selected_page_count(chunk))
        if pages > max_pages_per_file:
            rows.append({
                **chunk,
                "page_count": pages,
                "assignment_order": "",
                "token_alias": "",
                "token_env": "",
                "token_label": "",
                "assignment_status": "blocked",
                "reason_code": "blocked_needs_smaller_partition",
                "remaining_pages_after_assignment": "",
            })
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
            rows.append({
                **chunk,
                "page_count": pages,
                "assignment_order": "",
                "token_alias": "",
                "token_env": "",
                "token_label": "",
                "assignment_status": "blocked",
                "reason_code": reason,
                "remaining_pages_after_assignment": "",
            })
            continue

        budget = remaining[assigned.token_alias]
        after = None if budget is None else max(0, budget - pages)
        remaining[assigned.token_alias] = after
        rows.append({
            **chunk,
            "page_count": pages,
            "assignment_order": order,
            "token_alias": assigned.token_alias,
            "token_env": assigned.token_env,
            "token_label": assigned.token_label,
            "assignment_status": "assigned",
            "reason_code": "fits_token_budget",
            "remaining_pages_after_assignment": "" if after is None else after,
        })
        order += 1
    return rows


def group_assigned_chunks_into_requests(
    assigned_chunks: list[dict[str, Any]],
    *,
    max_files: int = 50,
    target_pages: int = 200,
    max_pages: int = 240,
) -> list[dict[str, Any]]:
    """Group assigned chunks into API request batches without network calls."""
    policy = ApiUploadBatchingPolicy(max_files=max_files, target_pages=target_pages, max_pages=max_pages).normalized()
    groups: list[dict[str, Any]] = []
    current: list[dict[str, Any]] = []
    current_pages = 0
    for chunk in assigned_chunks:
        pages = max(1, selected_page_count(chunk))
        if current and (
            len(current) >= policy.max_files
            or current_pages + pages > policy.max_pages
            or current_pages >= policy.target_pages
        ):
            groups.append({"chunks": current, "chunk_count": len(current), "total_pages": current_pages})
            current = []
            current_pages = 0
        current.append(chunk)
        current_pages += pages
    if current:
        groups.append({"chunks": current, "chunk_count": len(current), "total_pages": current_pages})
    return groups


def group_assigned_chunks_by_token_into_requests(
    assigned_chunks: list[dict[str, Any]],
    *,
    max_files: int = 50,
    target_pages: int = 200,
    max_pages: int = 240,
) -> list[dict[str, Any]]:
    """Run the request-batch small loop separately inside each token allocation."""
    out: list[dict[str, Any]] = []
    by_token: dict[str, list[dict[str, Any]]] = {}
    token_order: list[str] = []
    for row in assigned_chunks:
        if str(row.get("assignment_status", "assigned")).lower() != "assigned":
            continue
        token_alias = str(row.get("token_alias", "") or "single_token").strip() or "single_token"
        if token_alias not in by_token:
            by_token[token_alias] = []
            token_order.append(token_alias)
        by_token[token_alias].append(row)

    request_index = 1
    for token_alias in token_order:
        groups = group_assigned_chunks_into_requests(
            by_token[token_alias],
            max_files=max_files,
            target_pages=target_pages,
            max_pages=max_pages,
        )
        for group in groups:
            out.append({
                **group,
                "request_batch_id": f"REQ{request_index:03d}",
                "token_alias": token_alias,
            })
            request_index += 1
    return out


def request_batch_contract_rows(
    assigned_chunks: list[dict[str, Any]],
    *,
    max_files: int = 50,
    target_pages: int = 200,
    max_pages: int = 240,
) -> list[dict[str, str]]:
    """Return compact rows describing request batches for a planned upload."""
    policy = ApiUploadBatchingPolicy(max_files=max_files, target_pages=target_pages, max_pages=max_pages).normalized()
    rows: list[dict[str, str]] = []
    for index, group in enumerate(group_assigned_chunks_into_requests(
        assigned_chunks,
        max_files=policy.max_files,
        target_pages=policy.target_pages,
        max_pages=policy.max_pages,
    ), start=1):
        chunk_count = int(group["chunk_count"])
        total_pages = int(group["total_pages"])
        rows.append({
            "request_batch_id": f"REQ{index:03d}",
            "chunk_count": str(chunk_count),
            "total_pages": str(total_pages),
            "batch_risk_status": batch_risk_status(chunk_count, total_pages, policy).value,
            "notes_code": "api_request_batch_contract",
        })
    return rows
