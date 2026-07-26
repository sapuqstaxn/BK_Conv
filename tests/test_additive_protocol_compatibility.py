import inspect

from book_pipeline_core.sections.section2_source_structure_inspection import (
    Section2SourceStructureInspectionPort,
)


def test_existing_inspection_port_signature_is_unchanged():
    signature = inspect.signature(
        Section2SourceStructureInspectionPort.inspect
    )
    assert list(signature.parameters) == [
        "self",
        "source_ref",
        "page_count",
        "outline_items",
        "page_texts",
        "selected_ranges",
        "first_pages",
        "toc_score_threshold",
        "heading_max_pages",
    ]
