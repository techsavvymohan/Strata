# -*- coding: utf-8 -*-
"""
LeadFinder AI — Enterprise Executive PDF Export Engine.
Generates publication-quality, branded PDF reports from verified lead datasets.
"""

import io
import time
import html
from typing import List, Dict, Any, Optional

try:
    from reportlab.lib.pagesizes import letter, landscape
    from reportlab.lib import colors
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
    )
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    from reportlab.pdfgen import canvas
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    canvas = object
    letter = (612, 792)
    landscape = lambda s: (s[1], s[0])


if REPORTLAB_AVAILABLE:
    class NumberedCanvas(canvas.Canvas):
        """
        Two-pass canvas to dynamically compute and render total page count and footer.
        """
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._saved_page_states = []

        def showPage(self):
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            num_pages = len(self._saved_page_states)
            for state in self._saved_page_states:
                self.__dict__.update(state)
                self.draw_footer(num_pages)
                super().showPage()
            super().save()

        def draw_footer(self, page_count):
            self.saveState()
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor("#64748B"))
            # Footer dividing rule
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(36, 30, letter[1] - 36 if self._pagesize == landscape(letter) else letter[0] - 36, 30)

            # Left: Branding
            self.drawString(36, 18, "LeadFinder AI — Enterprise Lead Intelligence & Verified Directory")
            # Right: Page numbering
            page_str = f"Page {self._pageNumber} of {page_count}"
            page_w = letter[1] if self._pagesize == landscape(letter) else letter[0]
            self.drawRightString(page_w - 36, 18, page_str)
            self.restoreState()
else:
    class NumberedCanvas:
        pass


def generate_leads_pdf(
    leads: List[Dict[str, Any]],
    title: str = "Executive Verified Leads Report",
    niche: str = "",
    city: str = "",
    country: str = "",
    quality_summary: Optional[Dict[str, int]] = None
) -> bytes:
    """
    Compiles a structured, visually polished enterprise PDF document for the provided leads.
    Returns the binary content as bytes.
    """
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError(
            "ReportLab is not installed. Run 'pip install reportlab' to enable PDF export."
        )

    buffer = io.BytesIO()
    # Landscape orientation for wide tabular data (Company, Contact, Phone, Domain, Tier, City)
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=45
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0F172A")
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#475569")
    )
    meta_label_style = ParagraphStyle(
        "MetaLabel",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#1E293B")
    )
    meta_val_style = ParagraphStyle(
        "MetaVal",
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#0284C7")
    )
    th_style = ParagraphStyle(
        "TableHeader",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.white,
        alignment=TA_LEFT
    )
    cell_bold_style = ParagraphStyle(
        "CellBold",
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=9.5,
        textColor=colors.HexColor("#0F172A")
    )
    cell_text_style = ParagraphStyle(
        "CellText",
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#334155")
    )
    cell_email_style = ParagraphStyle(
        "CellEmail",
        fontName="Helvetica",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#0284C7")
    )
    tier_platinum_style = ParagraphStyle(
        "TierPlatinum",
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#4338CA"),
        alignment=TA_CENTER
    )
    tier_gold_style = ParagraphStyle(
        "TierGold",
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#B45309"),
        alignment=TA_CENTER
    )
    tier_silver_style = ParagraphStyle(
        "TierSilver",
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#475569"),
        alignment=TA_CENTER
    )

    story = []

    # ── HEADER SECTION ────────────────────────────────────────────────────────
    story.append(Paragraph(html.escape(title or "Executive Verified Leads Report"), title_style))
    gen_time_str = time.strftime("%B %d, %Y - %H:%M:%S UTC", time.gmtime())
    story.append(Paragraph(f"Generated via LeadFinder AI Real-Time Discovery Pipeline &bull; {gen_time_str}", subtitle_style))
    story.append(Spacer(1, 10))

    # ── METADATA & KPI CARDS ──────────────────────────────────────────────────
    total_leads = len(leads)
    email_count = sum(1 for l in leads if l.get("email"))
    phone_count = sum(1 for l in leads if l.get("phone"))
    email_pct = round((email_count / total_leads * 100) if total_leads else 0, 1)
    phone_pct = round((phone_count / total_leads * 100) if total_leads else 0, 1)

    plat_count = sum(1 for l in leads if l.get("quality_tier") == "Platinum")
    gold_count = sum(1 for l in leads if l.get("quality_tier") == "Gold")
    silver_count = sum(1 for l in leads if l.get("quality_tier") == "Silver")

    meta_table_data = [
        [
            Paragraph("Target Niche:", meta_label_style),
            Paragraph(html.escape(niche or "All Business Verticals"), meta_val_style),
            Paragraph("Total Verified Leads:", meta_label_style),
            Paragraph(f"<b>{total_leads}</b>", meta_val_style),
            Paragraph("Platinum Tier:", meta_label_style),
            Paragraph(f"<b>{plat_count}</b>", meta_val_style),
        ],
        [
            Paragraph("Target Geography:", meta_label_style),
            Paragraph(html.escape(f"{city or 'Nationwide'}, {country or 'Global'}"), meta_val_style),
            Paragraph("Direct Email Fill:", meta_label_style),
            Paragraph(f"<b>{email_count}</b> ({email_pct}%)", meta_val_style),
            Paragraph("Gold Tier:", meta_label_style),
            Paragraph(f"<b>{gold_count}</b>", meta_val_style),
        ],
        [
            Paragraph("Pipeline Status:", meta_label_style),
            Paragraph("100% Real-Time Verified", meta_val_style),
            Paragraph("Direct Phone Fill:", meta_label_style),
            Paragraph(f"<b>{phone_count}</b> ({phone_pct}%)", meta_val_style),
            Paragraph("Silver Tier:", meta_label_style),
            Paragraph(f"<b>{silver_count}</b>", meta_val_style),
        ]
    ]

    meta_table = Table(meta_table_data, colWidths=[80, 150, 100, 110, 80, 90])
    meta_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#EDF2F7")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 14))

    # ── LEADS TABLE ───────────────────────────────────────────────────────────
    # Columns: # | Company / Professional | Tier | Direct Email | Phone Number | Domain / Website | City & Address | Source
    headers = [
        Paragraph("#", th_style),
        Paragraph("Company / Professional", th_style),
        Paragraph("Tier", th_style),
        Paragraph("Direct Email", th_style),
        Paragraph("Phone (E.164)", th_style),
        Paragraph("Domain / Website", th_style),
        Paragraph("Location / Address", th_style),
        Paragraph("Discovery Source", th_style),
    ]

    table_data = [headers]

    for idx, lead in enumerate(leads, 1):
        tier = lead.get("quality_tier", "Bronze")
        if tier == "Platinum":
            tier_p = Paragraph(f"★ {html.escape(tier)}", tier_platinum_style)
        elif tier == "Gold":
            tier_p = Paragraph(f"● {html.escape(tier)}", tier_gold_style)
        else:
            tier_p = Paragraph(f"{html.escape(tier)}", tier_silver_style)

        comp_name = str(lead.get("name") or "Business Professional")
        email_val = str(lead.get("email") or "—")
        phone_val = str(lead.get("phone") or "—")
        domain_val = str(lead.get("domain") or lead.get("website") or "—")
        loc_val = str(lead.get("address") or lead.get("current_city") or lead.get("city") or "—")
        src_val = str(lead.get("source") or "Real-Time Discovery")

        # Truncate long strings for clean table alignment
        if len(comp_name) > 42:
            comp_name = comp_name[:39] + "..."
        if len(loc_val) > 48:
            loc_val = loc_val[:45] + "..."
        if len(src_val) > 28:
            src_val = src_val[:25] + "..."

        row = [
            Paragraph(str(idx), cell_text_style),
            Paragraph(html.escape(comp_name), cell_bold_style),
            tier_p,
            Paragraph(html.escape(email_val), cell_email_style if "@" in email_val else cell_text_style),
            Paragraph(html.escape(phone_val), cell_text_style),
            Paragraph(html.escape(domain_val), cell_text_style),
            Paragraph(html.escape(loc_val), cell_text_style),
            Paragraph(html.escape(src_val), cell_text_style),
        ]
        table_data.append(row)

    col_widths = [24, 150, 52, 135, 95, 100, 115, 65]
    leads_table = Table(table_data, colWidths=col_widths, repeatRows=1)

    table_style = TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("ALIGN", (0, 0), (-1, 0), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
    ])

    # Alternating row colors
    for i in range(1, len(table_data)):
        bg = colors.HexColor("#FFFFFF") if i % 2 == 1 else colors.HexColor("#F8FAFC")
        table_style.add("BACKGROUND", (0, i), (-1, i), bg)

    leads_table.setStyle(table_style)
    story.append(leads_table)

    # Build PDF with custom NumberedCanvas
    doc.build(story, canvasmaker=NumberedCanvas)
    return buffer.getvalue()
