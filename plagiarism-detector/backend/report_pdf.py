"""Generate downloadable PDF plagiarism reports using ReportLab."""
import os
from datetime import datetime
from typing import Any, Dict

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def build_pdf_report(report_data: Dict[str, Any], out_path: str) -> str:
    """Write PDF to out_path; returns absolute path."""
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)

    doc = SimpleDocTemplate(
        out_path,
        pagesize=letter,
        rightMargin=72,
        leftMargin=72,
        topMargin=72,
        bottomMargin=18,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=12,
        textColor=colors.HexColor("#1e3a5f"),
    )
    body = styles["Normal"]

    story = []
    story.append(Paragraph("Plagiarism Analysis Report", title_style))
    story.append(
        Paragraph(
            f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
            styles["Italic"],
        )
    )
    story.append(Spacer(1, 0.2 * inch))

    pct = report_data.get("plagiarism_percent", 0)
    ai = report_data.get("ai_probability", 0)
    story.append(Paragraph(f"<b>Overall plagiarism score:</b> {pct}%", body))
    story.append(Paragraph(f"<b>AI-generated probability:</b> {round(ai * 100, 2)}%", body))
    hints = report_data.get("ai_assistant_hints") or []
    if hints:
        story.append(Spacer(1, 0.08 * inch))
        story.append(
            Paragraph(
                "<b>AI assistant phrasing (indicative only):</b> common wording sometimes "
                "seen with ChatGPT, Gemini, Claude, etc. — not proof of a specific product.",
                body,
            )
        )
        for h in hints[:6]:
            tools = ", ".join(h.get("tools") or [])
            story.append(
                Paragraph(f"• {tools}: {h.get('label', '')}", body),
            )
    story.append(Spacer(1, 0.15 * inch))

    ds = report_data.get("declared_source")
    if ds and ds.get("url"):
        story.append(Paragraph("<b>Declared source page</b>", styles["Heading2"]))
        sim = float(ds.get("document_similarity", 0) or 0)
        note = ds.get("note") or ""
        story.append(
            Paragraph(
                f"URL: {ds.get('url')} — document match ~{sim:.0%}. {note}",
                body,
            )
        )
        story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("<b>Web sources</b>", styles["Heading2"]))
    for s in report_data.get("web_sources", [])[:15]:
        u = s.get("url", "")
        t = s.get("title", "") or "Untitled"
        sim = s.get("similarity", 0)
        story.append(Paragraph(f"• {t} — {sim:.0%} match — {u}", body))
    story.append(Spacer(1, 0.1 * inch))

    story.append(Paragraph("<b>Internal matches</b>", styles["Heading2"]))
    for h in report_data.get("internal_hits", []):
        story.append(
            Paragraph(
                f"• Doc #{h.get('document_id')} ({h.get('filename')}): "
                f"{float(h.get('similarity', 0)):.2%}",
                body,
            )
        )
    story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph("<b>Flagged sentences (excerpt)</b>", styles["Heading2"]))
    for row in report_data.get("sentences", [])[:40]:
        if not row.get("matched"):
            continue
        txt = (row.get("text") or "")[:400]
        story.append(Paragraph(f"… {txt}", body))

    doc.build(story)
    return os.path.abspath(out_path)
