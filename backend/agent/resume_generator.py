import os
import json
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable


def generate_tailored_pdf_resume(profile_dict: dict, job_dict: dict, output_path: str) -> str:
    """
    Generates a clean, modern, ATS-friendly PDF resume tailored with keywords for the target job.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40,
    )

    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#1e1b4b"),
        alignment=0,
    )
    
    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#6366f1"),
    )
    
    contact_style = ParagraphStyle(
        "Contact",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#475569"),
    )

    section_heading = ParagraphStyle(
        "SectionHeading",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#0f172a"),
        spaceBefore=8,
        spaceAfter=4,
    )

    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#334155"),
    )

    job_title_style = ParagraphStyle(
        "JobTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#1e293b"),
    )

    company_date_style = ParagraphStyle(
        "CompanyDate",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#64748b"),
        alignment=2,
    )

    bullet_style = ParagraphStyle(
        "BulletText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#334155"),
        leftIndent=12,
        firstLineIndent=-8,
        spaceAfter=2,
    )

    elements = []

    # 1. Header (Name, Headline, Contact)
    full_name = profile_dict.get("full_name", "Alex Morgan")
    headline = profile_dict.get("headline", "Senior Software Engineer")
    elements.append(Paragraph(full_name, title_style))
    elements.append(Spacer(1, 2))
    elements.append(Paragraph(headline, subtitle_style))
    elements.append(Spacer(1, 4))

    contacts = [
        profile_dict.get("email", ""),
        profile_dict.get("phone", ""),
        profile_dict.get("location", ""),
        profile_dict.get("linkedin_url", ""),
        profile_dict.get("portfolio_url", "")
    ]
    contact_line = " &nbsp;|&nbsp; ".join([c for c in contacts if c])
    elements.append(Paragraph(contact_line, contact_style))
    elements.append(Spacer(1, 6))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1"), spaceAfter=8))

    # 2. Executive Summary (Tailored for target role)
    target_role = job_dict.get("title", "Software Engineer")
    target_company = job_dict.get("company", "the company")
    summary = profile_dict.get("summary", "")
    tailored_summary = (
        f"{summary} Targeting the <b>{target_role}</b> role at <b>{target_company}</b> with demonstrated success "
        f"delivering high-scale resilient architectures and modern software solutions."
    )
    elements.append(Paragraph("PROFESSIONAL SUMMARY", section_heading))
    elements.append(Paragraph(tailored_summary, body_style))
    elements.append(Spacer(1, 6))

    # 3. Technical Skills (prioritize matching skills)
    skills = profile_dict.get("skills", [])
    required_skills = job_dict.get("required_skills", [])
    
    # Sort skills so matching required skills come first
    matched = [s for s in skills if any(r.lower() in s.lower() or s.lower() in r.lower() for r in required_skills)]
    others = [s for s in skills if s not in matched]
    ordered_skills = matched + others

    elements.append(Paragraph("TECHNICAL SKILLS & EXPERTISE", section_heading))
    skills_text = f"<b>Core & Matching:</b> {', '.join(ordered_skills[:8])}<br/><b>Additional:</b> {', '.join(ordered_skills[8:])}"
    elements.append(Paragraph(skills_text, body_style))
    elements.append(Spacer(1, 6))

    # 4. Work Experience
    elements.append(Paragraph("PROFESSIONAL EXPERIENCE", section_heading))
    experiences = profile_dict.get("experience", [])
    for exp in experiences:
        title = exp.get("title", "")
        company = exp.get("company", "")
        period = exp.get("period", "")
        location = exp.get("location", "")
        
        header_table = Table(
            [[
                Paragraph(f"<b>{title}</b> &nbsp;|&nbsp; <font color='#4f46e5'>{company}</font>", job_title_style),
                Paragraph(f"{period} &nbsp;|&nbsp; {location}", company_date_style)
            ]],
            colWidths=[330, 200]
        )
        header_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('LEFTPADDING', (0,0), (-1,-1), 0),
            ('RIGHTPADDING', (0,0), (-1,-1), 0),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
            ('TOPPADDING', (0,0), (-1,-1), 2),
        ]))
        elements.append(header_table)

        highlights = exp.get("highlights", [])
        for hl in highlights:
            elements.append(Paragraph(f"• {hl}", bullet_style))
        elements.append(Spacer(1, 4))

    # 5. Education & Certifications
    elements.append(Spacer(1, 2))
    elements.append(Paragraph("EDUCATION & CREDENTIALS", section_heading))
    education = profile_dict.get("education", [])
    for edu in education:
        degree = edu.get("degree", "")
        school = edu.get("school", "")
        year = edu.get("year", "")
        elements.append(Paragraph(f"<b>{degree}</b> — {school} &nbsp;({year})", body_style))

    doc.build(elements)
    return output_path
