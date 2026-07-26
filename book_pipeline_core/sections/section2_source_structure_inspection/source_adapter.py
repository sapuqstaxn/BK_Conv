"""Read-only PyMuPDF adapter for collecting source capability facts."""

from __future__ import annotations

from pathlib import Path

from .contracts import InspectionWarning, PdfSourceSnapshot, RenderProbe


def _load_pymupdf():
    try:
        import pymupdf as fitz
    except ImportError:
        try:
            import fitz
        except ImportError as exc:
            raise RuntimeError(
                "PyMuPDF is required for PDF capability assessment. "
                "Install the 'pymupdf' package."
            ) from exc
    return fitz


class PyMuPdfSourceAdapter:
    """Open a PDF read-only and collect observations needed for capability assessment."""

    def snapshot(
        self,
        source_path: str | Path,
        *,
        password: str | None = None,
        front_matter_pages: int = 30,
        render_probe_page: int = 1,
    ) -> PdfSourceSnapshot:
        """Collect a bounded front-matter snapshot without writing files."""

        path = Path(source_path).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"PDF source does not exist: {path}")
        if not path.is_file():
            raise ValueError(f"PDF source is not a file: {path}")
        if front_matter_pages < 0:
            raise ValueError("front_matter_pages must be non-negative")
        if render_probe_page < 1:
            raise ValueError("render_probe_page must be 1-based")

        fitz = _load_pymupdf()
        warnings: list[InspectionWarning] = []

        try:
            document = fitz.open(path)
        except Exception as exc:
            raise ValueError(f"Unable to open PDF source '{path}': {exc}") from exc

        with document:
            encrypted = bool(getattr(document, "needs_pass", False))
            accessible = True

            if encrypted:
                if password is None:
                    accessible = False
                    warnings.append(
                        InspectionWarning(
                            code="pdf_password_required",
                            message="PDF is encrypted and requires a password.",
                            source_kind="pdf_adapter",
                        )
                    )
                else:
                    try:
                        authenticated = bool(document.authenticate(password))
                    except Exception as exc:
                        authenticated = False
                        warnings.append(
                            InspectionWarning(
                                code="pdf_password_check_failed",
                                message=f"PDF password check failed: {exc}",
                                source_kind="pdf_adapter",
                            )
                        )
                    if not authenticated:
                        accessible = False
                        warnings.append(
                            InspectionWarning(
                                code="pdf_password_rejected",
                                message="The supplied PDF password was rejected.",
                                source_kind="pdf_adapter",
                            )
                        )

            page_count = int(getattr(document, "page_count", 0) or 0)
            if not accessible:
                return PdfSourceSnapshot(
                    source_ref=path.as_posix(),
                    page_count=page_count,
                    encrypted=encrypted,
                    accessible=False,
                    outline_items=(),
                    page_texts=(),
                    render_probe=RenderProbe(
                        pdf_page=None,
                        available=False,
                        message="Rendering was not tested because the PDF is inaccessible.",
                    ),
                    warnings=tuple(warnings),
                )

            outline_items = self._read_outline(document, warnings)
            page_texts = self._read_front_matter_text(
                document,
                page_count=page_count,
                front_matter_pages=front_matter_pages,
                warnings=warnings,
            )
            render_probe = self._probe_rendering(
                document,
                page_count=page_count,
                render_probe_page=render_probe_page,
                warnings=warnings,
            )

            return PdfSourceSnapshot(
                source_ref=path.as_posix(),
                page_count=page_count,
                encrypted=encrypted,
                accessible=True,
                outline_items=outline_items,
                page_texts=page_texts,
                render_probe=render_probe,
                warnings=tuple(warnings),
            )

    @staticmethod
    def _read_outline(document, warnings: list[InspectionWarning]) -> tuple[tuple[object, ...], ...]:
        try:
            rows = document.get_toc(simple=True)
        except Exception as exc:
            warnings.append(
                InspectionWarning(
                    code="embedded_outline_read_failed",
                    message=f"Embedded outline could not be read: {exc}",
                    source_kind="pdf_adapter",
                )
            )
            return ()

        return tuple(tuple(row) for row in rows)

    @staticmethod
    def _read_front_matter_text(
        document,
        *,
        page_count: int,
        front_matter_pages: int,
        warnings: list[InspectionWarning],
    ) -> tuple[str, ...]:
        limit = min(page_count, front_matter_pages)
        texts: list[str] = []

        for page_index in range(limit):
            try:
                page = document.load_page(page_index)
                text = page.get_text("text") or ""
            except Exception as exc:
                text = ""
                warnings.append(
                    InspectionWarning(
                        code="page_text_extraction_failed",
                        message=f"Text extraction failed for PDF page {page_index + 1}: {exc}",
                        source_kind="pdf_adapter",
                        pdf_page=page_index + 1,
                    )
                )
            texts.append(text)

        return tuple(texts)

    @staticmethod
    def _probe_rendering(
        document,
        *,
        page_count: int,
        render_probe_page: int,
        warnings: list[InspectionWarning],
    ) -> RenderProbe:
        if page_count < 1:
            return RenderProbe(
                pdf_page=None,
                available=False,
                message="PDF has no pages to render.",
            )

        page_number = min(render_probe_page, page_count)
        page_index = page_number - 1

        try:
            page = document.load_page(page_index)
            pixmap = page.get_pixmap(alpha=False)
        except Exception as exc:
            warnings.append(
                InspectionWarning(
                    code="page_render_probe_failed",
                    message=f"Rendering probe failed for PDF page {page_number}: {exc}",
                    source_kind="pdf_adapter",
                    pdf_page=page_number,
                )
            )
            return RenderProbe(
                pdf_page=page_number,
                available=False,
                message="Page rendering probe failed.",
            )

        return RenderProbe(
            pdf_page=page_number,
            available=True,
            pixel_width=int(pixmap.width),
            pixel_height=int(pixmap.height),
            message="Page rendered successfully in memory; no image file was written.",
        )
