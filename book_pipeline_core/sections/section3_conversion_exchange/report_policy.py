"""Section 3 compact report-policy helpers.

Architecture.5 makes Section 3 report policy executable without moving behavior.
These helpers are pure and do not read/write project files.

Legacy handle: S3-LH-007. Reports summarize identity; they do not own it.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Iterable


def is_absolute_path_text(value: str) -> bool:
    """Return True for POSIX/Windows absolute path-looking text."""
    text = str(value or "").strip()
    if not text:
        return False
    if text.startswith(("/", "\\")):
        return True
    return bool(re.match(r"^[A-Za-z]:[\\/]", text))


def require_no_absolute_path(value: str) -> bool:
    """Return True when a value is safe as compact report identity text."""
    return not is_absolute_path_text(value)


def compact_path_reference(path_group: str, path_suffix: str = "") -> dict[str, str]:
    """Return a grouped path reference without allowing absolute-path identity.

    Reports may carry a broad path group plus compact suffix. They should not
    use full absolute paths as default identity carriers.
    """
    group = str(path_group or "").strip()
    suffix = str(path_suffix or "").replace("\\", "/").strip("/")
    if is_absolute_path_text(group) or is_absolute_path_text(suffix):
        return {
            "path_group": group,
            "path_suffix": suffix,
            "path_reference_status": "blocked_absolute_path",
            "reason_code": "ABSOLUTE_PATH_NOT_REPORT_IDENTITY",
        }
    if not group:
        return {
            "path_group": "",
            "path_suffix": suffix,
            "path_reference_status": "missing_group",
            "reason_code": "MISSING_PATH_GROUP",
        }
    return {
        "path_group": group,
        "path_suffix": suffix,
        "path_reference_status": "ok",
        "reason_code": "",
    }


def truncate_preview(values: Iterable[Any], limit: int = 20, *, separator: str = ";") -> str:
    """Return a compact, deterministic preview string."""
    clean: list[str] = []
    seen: set[str] = set()
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        clean.append(text)
        seen.add(text)
    safe_limit = max(0, int(limit or 0))
    if safe_limit == 0:
        return f"...(+{len(clean)} more)" if clean else ""
    head = clean[:safe_limit]
    more = len(clean) - len(head)
    out = separator.join(head)
    if more > 0:
        out += f"{separator}...(+{more} more)"
    return out


def status_count(rows: Iterable[dict], field: str, value: str) -> int:
    """Count rows whose field exactly matches value as text."""
    expected = str(value)
    return sum(1 for row in rows if str(row.get(field, "")) == expected)


def grouped_status_counts(rows: Iterable[dict], field: str) -> dict[str, int]:
    """Return sorted status counts for compact reporting."""
    grouped: dict[str, int] = {}
    for row in rows:
        key = str(row.get(field, "") or "")
        grouped[key] = grouped.get(key, 0) + 1
    return dict(sorted(grouped.items(), key=lambda item: item[0]))


def relative_suffix_for_report(path: str | Path, base: str | Path = "") -> str:
    """Return compact suffix if path is under base, else path-like name only."""
    path_obj = Path(str(path or ""))
    if not str(path_obj):
        return ""
    if base:
        try:
            return path_obj.resolve().relative_to(Path(str(base)).resolve()).as_posix()
        except Exception:
            pass
    return path_obj.name if is_absolute_path_text(str(path_obj)) else str(path_obj).replace("\\", "/").strip("/")
