"""In-memory rendering of PDF capability assessments."""

from __future__ import annotations

import html

from .contracts import PdfCapabilityAssessment


def _markdown_cell(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_capability_report_markdown(
    assessment: PdfCapabilityAssessment,
) -> str:
    """Render a human-readable Markdown report without writing it."""

    recommended = ", ".join(assessment.recommended_route_ids) or "none"
    lines = [
        "# PDF Structure-Recovery Capability Assessment",
        "",
        f"- Source: `{assessment.source_ref}`",
        f"- Physical pages: `{assessment.page_count}`",
        f"- Accessible: `{'yes' if assessment.accessible else 'no'}`",
        f"- Encrypted: `{'yes' if assessment.encrypted else 'no'}`",
        f"- Recommended immediate routes: `{recommended}`",
        "",
        "## Source capabilities",
        "",
        "| Channel | Status | Details |",
        "|---|---|---|",
        (
            f"| Embedded outline | {_markdown_cell(assessment.outline.status)} | "
            f"{_markdown_cell(assessment.outline.message)} "
            f"(valid {assessment.outline.valid_entry_count}/"
            f"{assessment.outline.entry_count}) |"
        ),
        (
            f"| Extractable text | {_markdown_cell(assessment.text_layer.status)} | "
            f"{_markdown_cell(assessment.text_layer.message)} "
            f"(sampled {assessment.text_layer.sampled_page_count}; "
            f"meaningful {assessment.text_layer.meaningful_page_count}) |"
        ),
        (
            f"| Page rendering | {_markdown_cell(assessment.rendering.status)} | "
            f"{_markdown_cell(assessment.rendering.message)} |"
        ),
        "",
        "## Recovery routes",
        "",
        "| Priority | Route | Disposition | Mode | Rationale |",
        "|---:|---|---|---|---|",
    ]

    for route in assessment.routes:
        lines.append(
            f"| {route.priority} | `{_markdown_cell(route.route_id)}` | "
            f"{_markdown_cell(route.disposition)} | "
            f"{_markdown_cell(route.operation_mode)} | "
            f"{_markdown_cell(route.rationale)} |"
        )

    for route in assessment.routes:
        if not route.next_actions:
            continue
        lines.extend(
            [
                "",
                f"### `{route.route_id}` next actions",
                "",
                *[f"- {action}" for action in route.next_actions],
            ]
        )

    if assessment.text_layer.likely_toc_pages:
        pages = ", ".join(
            str(page)
            for page in assessment.text_layer.likely_toc_pages
        )
        lines.extend(
            [
                "",
                "## TOC-like text candidates",
                "",
                f"Physical PDF pages: `{pages}`",
            ]
        )

    if assessment.warnings:
        lines.extend(["", "## Warnings", ""])
        for warning in assessment.warnings:
            page = f" (PDF page {warning.pdf_page})" if warning.pdf_page else ""
            lines.append(f"- `{warning.code}`{page}: {warning.message}")

    lines.extend(
        [
            "",
            "## Boundary",
            "",
            (
                "This report assesses available recovery channels only. It does "
                "not create a chapter plan, virtual structure, conversion evidence, "
                "upload partition, or OCR-assistant transaction."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def render_capability_report_html(
    assessment: PdfCapabilityAssessment,
) -> str:
    """Render a compact standalone HTML report without writing it."""

    route_rows = "".join(
        (
            "<tr>"
            f"<td>{route.priority}</td>"
            f"<td><code>{html.escape(route.route_id)}</code></td>"
            f"<td>{html.escape(route.disposition)}</td>"
            f"<td>{html.escape(route.operation_mode)}</td>"
            f"<td>{html.escape(route.rationale)}</td>"
            "</tr>"
        )
        for route in assessment.routes
    )
    warning_items = "".join(
        (
            "<li>"
            f"<code>{html.escape(warning.code)}</code>: "
            f"{html.escape(warning.message)}"
            "</li>"
        )
        for warning in assessment.warnings
    ) or "<li>None</li>"

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>PDF Capability Assessment</title>
<style>
body {{ font-family: system-ui, sans-serif; max-width: 1100px; margin: 2rem auto; padding: 0 1rem; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #bbb; padding: 0.5rem; text-align: left; vertical-align: top; }}
code {{ white-space: nowrap; }}
.notice {{ border-left: 4px solid #777; padding-left: 1rem; }}
</style>
</head>
<body>
<h1>PDF Structure-Recovery Capability Assessment</h1>
<p><strong>Source:</strong> <code>{html.escape(assessment.source_ref)}</code></p>
<ul>
<li>Physical pages: {assessment.page_count}</li>
<li>Accessible: {"yes" if assessment.accessible else "no"}</li>
<li>Encrypted: {"yes" if assessment.encrypted else "no"}</li>
<li>Embedded outline: {html.escape(assessment.outline.status)}</li>
<li>Extractable text: {html.escape(assessment.text_layer.status)}</li>
<li>Page rendering: {html.escape(assessment.rendering.status)}</li>
</ul>
<h2>Recovery routes</h2>
<table>
<thead><tr><th>Priority</th><th>Route</th><th>Disposition</th><th>Mode</th><th>Rationale</th></tr></thead>
<tbody>{route_rows}</tbody>
</table>
<h2>Warnings</h2>
<ul>{warning_items}</ul>
<p class="notice">This report assesses recovery channels only. It does not create a chapter plan, virtual structure, conversion evidence, upload partition, or OCR-assistant transaction.</p>
</body>
</html>
"""
