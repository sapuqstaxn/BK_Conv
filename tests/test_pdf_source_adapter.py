from pathlib import Path

import pytest

from book_pipeline_core.sections.section2_source_structure_inspection import (
    PyMuPdfCapabilityAssessmentDock,
    PyMuPdfSourceAdapter,
    Section2PdfCapabilityAssessmentPort,
)


fitz = pytest.importorskip("pymupdf")


def make_text_pdf(path: Path) -> None:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Contents\nChapter 1 Foundations ........ 7")
    second = document.new_page()
    second.insert_text((72, 72), "Chapter 1 Foundations")
    document.set_toc([[1, "Chapter 1", 2]])
    document.save(path)
    document.close()


def make_blank_pdf(path: Path) -> None:
    document = fitz.open()
    document.new_page()
    document.save(path)
    document.close()


def test_adapter_collects_outline_text_and_render_probe(tmp_path):
    source = tmp_path / "source.pdf"
    make_text_pdf(source)
    before = source.stat().st_mtime_ns

    snapshot = PyMuPdfSourceAdapter().snapshot(
        source,
        front_matter_pages=2,
    )

    assert snapshot.page_count == 2
    assert snapshot.accessible is True
    assert snapshot.outline_items[0][1] == "Chapter 1"
    assert "Contents" in snapshot.page_texts[0]
    assert snapshot.render_probe.available is True
    assert snapshot.render_probe.pixel_width
    assert source.stat().st_mtime_ns == before


def test_capability_dock_implements_additive_port(tmp_path):
    source = tmp_path / "source.pdf"
    make_text_pdf(source)
    dock = PyMuPdfCapabilityAssessmentDock()

    assert isinstance(dock, Section2PdfCapabilityAssessmentPort)
    assessment = dock.assess_pdf(source, front_matter_pages=2)

    assert assessment.outline.valid_entry_count == 1
    assert assessment.text_layer.likely_toc_pages == (1,)
    assert assessment.rendering.status == "available"


def test_blank_image_like_pdf_routes_to_manual_review(tmp_path):
    source = tmp_path / "blank.pdf"
    make_blank_pdf(source)

    assessment = PyMuPdfCapabilityAssessmentDock().assess_pdf(source)

    assert assessment.text_layer.status == "absent"
    assert assessment.rendering.status == "available"
    assert (
        "manually_locate_printed_contents"
        in assessment.recommended_route_ids
    )


def test_adapter_rejects_missing_source(tmp_path):
    with pytest.raises(FileNotFoundError):
        PyMuPdfSourceAdapter().snapshot(tmp_path / "missing.pdf")


def test_adapter_rejects_invalid_sampling_arguments(tmp_path):
    source = tmp_path / "source.pdf"
    make_blank_pdf(source)

    with pytest.raises(ValueError):
        PyMuPdfSourceAdapter().snapshot(source, front_matter_pages=-1)
    with pytest.raises(ValueError):
        PyMuPdfSourceAdapter().snapshot(source, render_probe_page=0)


def test_capability_assessment_creates_no_sidecar_files(tmp_path):
    source = tmp_path / "source.pdf"
    make_text_pdf(source)
    before = {path.name for path in tmp_path.iterdir()}

    PyMuPdfCapabilityAssessmentDock().assess_pdf(source)

    after = {path.name for path in tmp_path.iterdir()}
    assert after == before == {"source.pdf"}
