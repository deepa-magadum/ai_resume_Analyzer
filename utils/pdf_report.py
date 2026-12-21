"""Generate stylish downloadable PDF analysis reports using ReportLab."""

from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


# Brand Palette (Blue / Purple / White theme)
PRIMARY_BLUE = colors.HexColor("#2563EB")
PRIMARY_PURPLE = colors.HexColor("#7C3AED")
DARK_SLATE = colors.HexColor("#1E293B")
MUTED_GRAY = colors.HexColor("#64748B")
LIGHT_BG = colors.HexColor("#F4F6FF")
BORDER_COLOR = colors.HexColor("#E2E8F0")
SUCCESS_GREEN = colors.HexColor("#059669")
WARN_AMBER = colors.HexColor("#D97706")
DANGER_RED = colors.HexColor("#DC2626")


def _score_color(score: int):
    if score >= 75:
        return SUCCESS_GREEN
    if score >= 50:
        return WARN_AMBER
    return DANGER_RED


def generate_pdf_report(analysis: dict, user_name: str = "Candidate") -> BytesIO:
    """
    Build a polished PDF report in memory and return a seeked BytesIO stream.
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=1.5 * cm,
        leftMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title="AI Resume Analysis Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=20,
        leading=24,
        textColor=colors.white,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#E0E7FF"),
    )
    section_heading = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        leading=16,
        textColor=PRIMARY_BLUE,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyTextCustom",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=DARK_SLATE,
    )
    small_muted = ParagraphStyle(
        "SmallMuted",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=MUTED_GRAY,
    )

    elements = []

    # 1. Header Banner
    filename = escape(str(analysis.get("original_filename", "Resume")))
    target_role = escape(str(analysis.get("target_role", "General Software Role")))
    analyzed_at = escape(str(analysis.get("analyzed_at", ""))[:19])
    ai_source = escape(str(analysis.get("ai_source", "NLP Engine")))
    safe_user_name = escape(str(user_name or "Candidate"))

    banner_table = Table(
        [
            [
                Paragraph("AI Resume Analysis Report", title_style),
            ],
            [
                Paragraph(
                    f"Candidate: <b>{safe_user_name}</b> &nbsp;|&nbsp; File: <b>{filename}</b> "
                    f"&nbsp;|&nbsp; Target Role: <b>{target_role}</b><br/>"
                    f"Analyzed: {analyzed_at} &nbsp;|&nbsp; Engine: {ai_source}",
                    subtitle_style,
                )
            ],
        ],
        colWidths=[18 * cm],
    )
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PRIMARY_PURPLE),
                ("LEFTPADDING", (0, 0), (-1, -1), 16),
                ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                ("TOPPADDING", (0, 0), (-1, 0), 14),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 14),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    elements.append(banner_table)
    elements.append(Spacer(1, 14))

    # 2. Three Score Cards
    resume_score = int(analysis.get("resume_score", 0))
    ats_score = int(analysis.get("ats_score", 0))
    job_match = int(analysis.get("job_match_score", 0))

    score_cards = Table(
        [
            [
                Paragraph(f"<font size=9 color='#64748B'>OVERALL RESUME SCORE</font><br/><font size=22 color='{_score_color(resume_score).hexval()}'><b>{resume_score}/100</b></font>", ParagraphStyle("sc1", alignment=1, leading=24)),
                Paragraph(f"<font size=9 color='#64748B'>ATS COMPATIBILITY</font><br/><font size=22 color='{_score_color(ats_score).hexval()}'><b>{ats_score}/100</b></font>", ParagraphStyle("sc2", alignment=1, leading=24)),
                Paragraph(f"<font size=9 color='#64748B'>JOB MATCH PERCENTAGE</font><br/><font size=22 color='{_score_color(job_match).hexval()}'><b>{job_match}%</b></font>", ParagraphStyle("sc3", alignment=1, leading=24)),
            ]
        ],
        colWidths=[5.8 * cm, 5.8 * cm, 5.8 * cm],
        spaceAfter=10,
    )
    score_cards.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),
                ("BOX", (0, 0), (0, 0), 0.75, BORDER_COLOR),
                ("BOX", (1, 0), (1, 0), 0.75, BORDER_COLOR),
                ("BOX", (2, 0), (2, 0), 0.75, BORDER_COLOR),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    elements.append(score_cards)

    # 3. ATS & Resume Score Breakdown Table
    breakdown = analysis.get("score_breakdown", {}) or {}
    ats_parts = breakdown.get("ats_components", {}) or {}
    if ats_parts:
        elements.append(Paragraph("ATS Compatibility Breakdown", section_heading))
        rows = [["Evaluation Metric", "Score", "Max", "Status"]]
        for label, vals in ats_parts.items():
            sc = vals.get("score", 0)
            mx = vals.get("max", 10)
            pct = int(round((sc / mx) * 100)) if mx else 0
            status = "Strong" if pct >= 75 else ("Fair" if pct >= 50 else "Improve")
            rows.append([label, str(sc), str(mx), status])

        bd_table = Table(rows, colWidths=[8.5 * cm, 3 * cm, 3 * cm, 3.5 * cm])
        bd_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_BLUE),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ]
            )
        )
        elements.append(bd_table)

    # 4. Skills Summary
    elements.append(Paragraph("Identified Skills", section_heading))
    tech_skills = analysis.get("technical_skills", []) or []
    soft_skills = analysis.get("soft_skills", []) or []
    tech_str = escape(", ".join(tech_skills)) if tech_skills else "No technical skills detected."
    soft_str = escape(", ".join(soft_skills)) if soft_skills else "No soft skills detected."
    skills_tbl = Table(
        [
            [Paragraph(f"<b>Technical Skills ({len(tech_skills)})</b>", body_style), Paragraph(tech_str, body_style)],
            [Paragraph(f"<b>Soft Skills ({len(soft_skills)})</b>", body_style), Paragraph(soft_str, body_style)],
        ],
        colWidths=[4.5 * cm, 13.5 * cm],
    )
    skills_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(skills_tbl)

    # 5. Education & Experience Summary
    elements.append(Paragraph("Education & Work Experience Analysis", section_heading))
    edu = analysis.get("education_summary", {}) or {}
    exp = analysis.get("experience_summary", {}) or {}
    edu_text = (
        f"<b>Status:</b> {escape(str(edu.get('status', 'N/A')))}<br/>"
        f"<b>Degrees:</b> {escape(', '.join(edu.get('degrees', [])) or 'Not detected')}<br/>"
        f"<b>GPA / Score:</b> {escape(str(edu.get('gpa_or_score', 'Not specified')))}<br/>"
        f"<b>Institutions:</b> {escape(', '.join(edu.get('institutions', [])) or 'Not clearly identified')}"
    )
    exp_text = (
        f"<b>Status:</b> {escape(str(exp.get('status', 'N/A')))} ({escape(str(exp.get('level', 'Entry-Level')))})<br/>"
        f"<b>Est. Experience:</b> {int(exp.get('estimated_years', 0))} year(s) "
        f"| Internship: {'Yes' if exp.get('has_internship') else 'No'} "
        f"| Projects: {'Yes' if exp.get('has_projects') else 'No'}<br/>"
        f"<b>Action Verbs:</b> {int(exp.get('action_verbs_count', 0))} &nbsp;|&nbsp; "
        f"<b>Quantified Metrics:</b> {int(exp.get('quantified_metrics_count', 0))}"
    )
    edu_exp_tbl = Table(
        [
            [Paragraph("<b>Education</b>", body_style), Paragraph("<b>Work Experience</b>", body_style)],
            [Paragraph(edu_text, body_style), Paragraph(exp_text, body_style)],
        ],
        colWidths=[9 * cm, 9 * cm],
    )
    edu_exp_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BG),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(edu_exp_tbl)

    # 6. Keywords Comparison
    elements.append(Paragraph("Keyword Analysis (Matched vs Missing)", section_heading))
    matched_kw = analysis.get("matched_keywords", []) or []
    missing_kw = analysis.get("missing_keywords", []) or []
    kw_tbl = Table(
        [
            [Paragraph(f"<b>Matched Keywords ({len(matched_kw)})</b>", body_style), Paragraph(escape(", ".join(matched_kw)) or "None detected", body_style)],
            [Paragraph(f"<b>Missing Keywords ({len(missing_kw)})</b>", body_style), Paragraph(escape(", ".join(missing_kw)) or "Great! No critical keywords missing.", body_style)],
        ],
        colWidths=[4.8 * cm, 13.2 * cm],
    )
    kw_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#ECFDF5")),
                ("BACKGROUND", (0, 1), (0, 1), colors.HexColor("#FEF2F2")),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(kw_tbl)

    # 7. AI Improvement Suggestions
    elements.append(Paragraph("AI-Powered Improvement Suggestions", section_heading))
    suggestions = analysis.get("suggestions", []) or []
    if suggestions:
        s_rows = [["Priority", "Category", "Recommendation"]]
        for tip in suggestions:
            prio = escape(str(tip.get("priority", "Medium")))
            cat = escape(str(tip.get("category", "General")))
            detail = f"<b>{escape(str(tip.get('title', '')))}:</b> {escape(str(tip.get('detail', '')))}"
            s_rows.append([prio, cat, Paragraph(detail, body_style)])
        s_tbl = Table(s_rows, colWidths=[2.2 * cm, 2.8 * cm, 13 * cm], repeatRows=1)
        s_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_PURPLE),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BG]),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("ALIGN", (0, 0), (1, -1), "CENTER"),
                ]
            )
        )
        elements.append(s_tbl)
    else:
        elements.append(Paragraph("Your resume looks well-optimized!", body_style))

    elements.append(Spacer(1, 14))
    elements.append(HRFlowable(width="100%", thickness=0.6, color=BORDER_COLOR))
    elements.append(Spacer(1, 6))
    elements.append(
        Paragraph(
            "Generated by AI Resume Analyzer &bull; Keep your resume concise, accurate, and tailored to each job description.",
            small_muted,
        )
    )

    doc.build(elements)
    buffer.seek(0)
    return buffer
