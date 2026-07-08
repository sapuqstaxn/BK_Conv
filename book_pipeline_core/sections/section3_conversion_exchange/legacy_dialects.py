"""Section 3 legacy naming dialect helpers.

These helpers keep old naming assumptions visible while architecture.4 moves
pure identity mechanics out of the monolith. They do not read/write project
files and do not make CSV files identity authority.

Legacy handle: S3-LH-002. Client task suffixes are accepted for compatibility.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import re

from book_pipeline_core.shared.naming import sanitize_name


def shorten_name(name: str, max_len: int = 48) -> str:
    """Shorten generated chunk/folder names like the legacy helper."""
    clean = sanitize_name(str(name or ""))
    if len(clean) <= max_len:
        return clean
    digest = hashlib.sha1(clean.encode("utf-8", errors="ignore")).hexdigest()[:8]
    keep = max(16, max_len - 9)
    return clean[:keep].rstrip("._-") + "_" + digest


def strip_uuid_suffix(name: str) -> str:
    """Strip UUID-like suffixes appended by some return folders."""
    return re.sub(r"[-_][0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$", "", str(name or ""))


def strip_task_suffix(name: str) -> str:
    """Strip long numeric task suffixes appended by web/API wrappers."""
    return re.sub(r"[_-]\d{10,}$", "", str(name or ""))


def strip_client_task_suffix(name: str) -> str:
    """Strip MinerU client task suffix: <upload>.pdf-<uuid/random> -> <upload>."""
    clean = str(name or "").strip()
    match = re.match(r"^(?P<stem>.+?)\.pdf-[A-Za-z0-9][A-Za-z0-9._-]{6,}$", clean, flags=re.IGNORECASE)
    if match:
        return match.group("stem")
    if clean.lower().endswith(".pdf"):
        return clean[:-4]
    return clean


def strip_known_return_wrappers(name: str) -> str:
    """Strip MinerU/web/client transport wrappers around upload names."""
    raw = Path(str(name or "")).name
    stem = Path(raw).stem if Path(raw).suffix else raw
    candidates = [raw, stem, strip_uuid_suffix(raw), strip_uuid_suffix(stem), strip_task_suffix(raw), strip_task_suffix(stem)]
    out: list[str] = []
    for candidate in candidates:
        if not candidate:
            continue
        value = candidate
        match = re.search(r"(.+?)\.pdf(?:[-_].*)?$", value, flags=re.IGNORECASE)
        if match:
            value = match.group(1)
        for prefix in ["web_MinerU_markdown_", "MinerU_markdown_", "web_mineru_markdown_", "mineru_markdown_"]:
            if value.startswith(prefix):
                value = value[len(prefix):]
                break
        match = re.match(r"MinerU_Batch_Export_\d{3,6}[_-](.+)$", value, flags=re.IGNORECASE)
        if match:
            value = match.group(1)
        value = strip_task_suffix(strip_uuid_suffix(value))
        if value:
            out.append(value)

    seen: set[str] = set()
    cleaned: list[str] = []
    for value in sorted(out, key=len, reverse=True):
        if value not in seen:
            cleaned.append(value)
            seen.add(value)
    return cleaned[0] if cleaned else stem


def name_aliases(name: str) -> set[str]:
    """Generate stable aliases for legacy return/upload names."""
    raw = str(name or "")
    base = Path(raw).name
    stem = Path(base).stem if Path(base).suffix else base
    candidates = {
        raw,
        base,
        stem,
        strip_uuid_suffix(base),
        strip_uuid_suffix(stem),
        strip_task_suffix(base),
        strip_task_suffix(stem),
    }
    out: set[str] = set()
    for candidate in candidates:
        if not candidate:
            continue
        out.add(sanitize_name(candidate))
        out.add(shorten_name(candidate))
        match = re.search(r"(.+?\.pdf)", candidate, flags=re.IGNORECASE)
        if match:
            out.add(sanitize_name(match.group(1)))
            out.add(shorten_name(match.group(1)))
            out.add(sanitize_name(Path(match.group(1)).stem))
            out.add(shorten_name(Path(match.group(1)).stem))
    return {item for item in out if item}


def upload_manifest_aliases(row: dict) -> set[str]:
    """Build accepted aliases from an old upload_manifest.csv row."""
    aliases: set[str] = set()
    for key in ["expected_pdf_name", "chunk_id", "unit_id", "title", "normalized_path", "return_path"]:
        value = row.get(key, "")
        if value:
            aliases |= name_aliases(str(value))
    upload_index = str(row.get("upload_index", "")).strip()
    if upload_index:
        try:
            aliases.add(f"{int(float(upload_index)):03d}")
        except Exception:
            aliases.add(upload_index)
    return aliases


def extract_upload_index(text: str) -> int | None:
    """Extract upload index from legacy/canonical upload names."""
    value = sanitize_name(str(text or ""))
    match = re.match(r"^(\d{1,6})(?:__|_)(?=[A-Za-z0-9])", value)
    if not match:
        return None
    try:
        return int(match.group(1))
    except Exception:
        return None


def extract_page_range(text: str) -> tuple[int, int] | None:
    """Extract common generated page ranges such as p0426-p0465."""
    value = sanitize_name(str(text or ""))
    patterns = [
        r"p(\d{1,6})[-_]p(\d{1,6})",
        r"pdf[_-]?pages?[_-]?(\d{1,6})[-_](\d{1,6})",
        r"(^|[^0-9])(\d{1,6})[-_](\d{1,6})([^0-9]|$)",
    ]
    for pattern in patterns:
        match = re.search(pattern, value, flags=re.IGNORECASE)
        if not match:
            continue
        numbers = [group for group in match.groups() if group and re.fullmatch(r"\d{1,6}", group)]
        if len(numbers) >= 2:
            start, end = int(numbers[0]), int(numbers[1])
            if start <= end:
                return start, end
    return None


def upload_name_dialect_aliases(name: str) -> set[str]:
    """Generate upload-name dialect aliases seen in web/client returns."""
    value = sanitize_name(str(name or ""))
    out = {value}
    match = re.match(r"^(\d{1,6})_([A-Za-z][A-Za-z0-9._=-]*?_p\d{1,6}[-_]p?\d{1,6})_(noisy|moderate|pristine)$", value, flags=re.IGNORECASE)
    if match:
        out.add(f"{int(match.group(1)):03d}__{match.group(2)}__{match.group(3).lower()}")
    match = re.match(r"^(\d{1,6})_(pages?_p\d{1,6}[-_]p?\d{1,6})_(noisy|moderate|pristine)$", value, flags=re.IGNORECASE)
    if match:
        out.add(f"{int(match.group(1)):03d}__{match.group(2)}__{match.group(3).lower()}")
    match = re.match(r"^(\d{1,6})__(.+?)__(noisy|moderate|pristine)$", value, flags=re.IGNORECASE)
    if match:
        out.add(f"{int(match.group(1)):03d}_{match.group(2)}_{match.group(3).lower()}")
    return {item for item in out if item}


def return_identity_candidate_names(*names: str) -> set[str]:
    """Build normalized candidate names for return identity matching."""
    candidates: set[str] = set()
    for name in names:
        if not name:
            continue
        raw = Path(str(name)).name
        stripped = strip_known_return_wrappers(raw)
        values = [raw, Path(raw).stem, stripped, Path(stripped).stem if Path(stripped).suffix else stripped]
        for value in values:
            if not value:
                continue
            candidates.add(value)
            candidates |= name_aliases(value)
            for alias in upload_name_dialect_aliases(value):
                candidates.add(alias)
                candidates |= name_aliases(alias)
    return {sanitize_name(item) for item in candidates if item}


def extract_quality_from_text(text: str) -> str:
    """Extract noisy/moderate/pristine from legacy names."""
    match = re.search(r"(?:^|[_-])(noisy|moderate|pristine)(?:$|[_-])", sanitize_name(str(text or "")), flags=re.IGNORECASE)
    return match.group(1).lower() if match else ""


def fallback_unit_id_from_upload_name(name: str) -> str:
    """Recover an old unit_id-like string from a legacy upload name."""
    value = sanitize_name(strip_known_return_wrappers(str(name or "")))
    match = re.match(r"^\d{1,6}__(.+?)__(?:noisy|moderate|pristine)$", value, flags=re.IGNORECASE)
    if match:
        return match.group(1)
    match = re.match(r"^\d{1,6}_(.+?)_(?:noisy|moderate|pristine)$", value, flags=re.IGNORECASE)
    if match:
        return match.group(1)
    return value


def legacy_name_candidates_from_path(path: Path | str, extra: list[str] | None = None) -> list[str]:
    """Return legacy path-derived identity candidates without storing full paths."""
    value = Path(str(path))
    names = [value.name, value.stem, strip_client_task_suffix(value.name), strip_client_task_suffix(value.stem)]
    for part in reversed(value.parts[-4:]):
        names.append(part)
        names.append(strip_client_task_suffix(part))
    if extra:
        names.extend([str(item) for item in extra if str(item).strip()])
    seen: set[str] = set()
    out: list[str] = []
    for name in names:
        cleaned = str(name or "").strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            out.append(cleaned)
    return out
