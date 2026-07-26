"""Controlled source-PDF intake and resolution."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Callable

from .layout import ensure_project_structure
from .manifest import parse_simple_manifest

EnsureStructure = Callable[[Path], None]
CopyFile = Callable[[Path, Path, bool], None]
ParseManifest = Callable[[Path], dict[str, str]]


def _copy_file_safely(src: Path, dst: Path, overwrite: bool = True) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        try:
            if os.path.samefile(src, dst):
                return
        except Exception:
            try:
                if src.resolve() == dst.resolve():
                    return
            except Exception:
                pass
        if not overwrite:
            return

    try:
        shutil.copy2(src, dst)
    except shutil.SameFileError:
        return
    except FileNotFoundError:
        dst.parent.mkdir(parents=True, exist_ok=True)
        with src.open("rb") as source, dst.open("wb") as target:
            shutil.copyfileobj(source, target)


def copy_uploaded_or_local_pdf_to_project(
    project: Path,
    pdf: Path,
    overwrite: bool = False,
    *,
    ensure_structure: EnsureStructure = ensure_project_structure,
    copy_file: CopyFile = _copy_file_safely,
) -> Path:
    """Register a selected PDF under the controlled physical name source.pdf."""

    ensure_structure(project)
    if not pdf.exists():
        raise SystemExit(f"PDF not found: {pdf}")

    target = project / "00_source_pdf" / "source.pdf"
    try:
        if pdf.resolve() == target.resolve():
            return target
    except Exception:
        pass

    if target.exists() and not overwrite:
        return target

    copy_file(pdf, target, True)
    return target


def get_source_pdf(
    project: Path,
    pdf_arg: str | None = None,
    *,
    parse_manifest: ParseManifest = parse_simple_manifest,
) -> Path:
    """Resolve explicit, registered, then single-candidate source PDFs."""

    if pdf_arg:
        path = Path(pdf_arg)
        if not path.is_absolute():
            path = (project / path).resolve()
        if not path.exists():
            raise SystemExit(f"PDF not found: {path}")
        return path

    data = parse_manifest(project)
    source_pdf = data.get("source_pdf", "")
    if source_pdf:
        path = Path(source_pdf)
        if not path.is_absolute():
            path = (project / path).resolve()
        if path.exists():
            return path

    candidates = list((project / "00_source_pdf").glob("*.pdf"))
    if len(candidates) == 1:
        return candidates[0]
    if not candidates:
        raise SystemExit(
            "No PDF found. Put one PDF in 00_source_pdf/ or pass --pdf path/to/file.pdf"
        )
    raise SystemExit(
        "Multiple PDFs found in 00_source_pdf/. Please pass --pdf explicitly."
    )
