"""Privacy-preserving investigation dossier generation (Text, Markdown, JSON, PDF)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .privacy import redact_text

OFFICIAL_REPORTING_CHANNELS = [
    {
        "name": "National Cyber Crime Helpline (1930)",
        "url": "tel:1930",
        "when": "Immediate action if any money, UPI transfer, or banking credential was shared.",
        "steps": [
            "Call 1930 immediately (golden-hour freeze window).",
            "Keep your bank account number, transaction UTR/RRN, and date/time ready.",
            "Ask your bank to freeze/flag the recipient transaction.",
        ],
    },
    {
        "name": "National Cyber Crime Reporting Portal (NCRP)",
        "url": "https://cybercrime.gov.in/",
        "when": "Formal cyber fraud complaint filing in India.",
        "steps": [
            "Gather uncropped screenshots of chats, offer letters, email headers, and payment receipts.",
            "File under 'Report Cyber Crime -> Financial Fraud' or 'Other Cyber Crime'.",
            "Save the acknowledgement number for police/bank follow-up.",
        ],
    },
    {
        "name": "DoT Chakshu (Sanchar Saathi)",
        "url": "https://sancharsaathi.gov.in/sfc/",
        "when": "Report unsolicited scam job calls, SMS, or WhatsApp/Telegram numbers even with zero financial loss.",
        "steps": [
            "Select 'Report Suspected Fraud Communications (Chakshu)'.",
            "Upload a screenshot showing the sender number/handle and solicitation message.",
        ],
    },
    {
        "name": "National Career Service",
        "url": "https://www.ncs.gov.in/",
        "when": "Check whether a claimed government recruitment programme is real. NCS services are free. Helpline 1514.",
        "steps": [
            "Open the official NCS website yourself.",
            "Do not pay a fee to anyone claiming to represent NCS.",
            "Call 1514 if you need the official helpline.",
        ],
    },
    {
        "name": "UIDAI biometric lock",
        "url": "https://uidai.gov.in/",
        "when": "If Aadhaar biometrics may have been captured or misused.",
        "steps": [
            "Use the official UIDAI site to lock Aadhaar biometrics.",
            "Do not share OTPs or biometric recordings with a recruiter.",
        ],
    },
    {
        "name": "MEA eMigrate Portal",
        "url": "https://emigrate.gov.in/",
        "when": "Verify overseas job offers, foreign employers, and registered recruiting agents.",
        "steps": [
            "Check whether the Recruiting Agent (RA) license number is active on eMigrate.",
            "Confirm employment requires a valid work visa rather than a tourist visa.",
        ],
    },
]


def _safe_checklist(checklist: list[dict] | None) -> list[dict]:
    if not checklist:
        return []
    cleaned = []
    for item in checklist[:12]:
        label = redact_text(str(item.get("label", ""))).redacted_text.strip()
        if label:
            cleaned.append({"label": label, "done": bool(item.get("done"))})
    return cleaned


def _category_heading(item: dict) -> str:
    return item.get("name") or "Concern found"


def _category_detail(item: dict) -> str:
    treatment = (
        "A harmful demand was found."
        if item.get("treatment") == "finding"
        else "This needs review."
    )
    how = "; ".join(item.get("how") or [])
    found = item.get("found") or item.get("recognises") or ""
    parts = [treatment]
    if found:
        parts.append(f"What this covers: {found}.")
    if how:
        parts.append(f"How it was found: {how}")
    elif item.get("note"):
        parts.append(item["note"])
    return " ".join(parts)


def _verification_line(investigation: dict, key: str, verified_key: str, label: str) -> str:
    checks = (investigation.get("source_verification") or {}).get(key) or {}
    status = checks.get("status") or ("Verified" if investigation.get(verified_key) else "Unverified")
    detail = checks.get("detail") or ""
    return f"{label}: {status}" + (f" — {detail}" if detail else "")


def build_dossier_payload(report: dict, checklist: list[dict] | None = None) -> dict:
    """Create a redaction-safe structured investigation dossier from an inspection report."""
    redacted_offer = redact_text(str(report.get("redacted_text", ""))).redacted_text
    notes_safe = _safe_checklist(checklist)
    return {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "tool": "Hirjo Local Investigation Workbench",
        "verdict": report.get("user_outcome") or report.get("risk", "Insufficient Evidence"),
        "status_label": report.get("recommended_action") or report.get("status_label", "Review Required"),
        "internal_risk": report.get("risk", "Insufficient Evidence"),
        "internal_status_label": report.get("status_label", "Review Required"),
        "limitation": report.get("limitation", ""),
        "privacy_summary": report.get("privacy", {}),
        "redacted_excerpt": redacted_offer[:4000],
        "evidence": report.get("evidence", []),
        "review_signals": report.get("review_signals", []),
        "investigation": report.get("investigation", {}),
        "ranking": report.get("ranking"),
        "ranking_skipped": report.get("ranking_skipped"),
        "graph_typologies": report.get("graph", {}).get("matched_typologies", []),
        "graph_paths": [p.get("summary", "") for p in report.get("graph", {}).get("reasoning_paths", [])],
        "rag_guidance": report.get("rag", {}).get("grounded_guidance", []),
        "rag_sources": [
            {
                "citation_id": s.get("citation_id"),
                "title": s.get("title"),
                "authority": s.get("authority"),
                "url": s.get("url"),
                "relevance": s.get("relevance"),
            }
            for s in report.get("rag", {}).get("sources", [])
        ],
        "actions": report.get("actions", []),
        "checklist": notes_safe,
        "official_reporting_channels": OFFICIAL_REPORTING_CHANNELS,
        "india_guidance": report.get("india_guidance", ""),
    }


def render_text_dossier(dossier: dict) -> str:
    lines = [
        "Hirjo — Local Fraud Investigation Dossier",
        f"Generated: {dossier['generated_at_utc']}",
        f"Result: {dossier['verdict']}",
        f"Recommended action: {dossier['status_label']}",
        "",
        "What was found",
    ]
    investigation = dossier.get("investigation") or {}
    categories = investigation.get("categories") or []
    if categories:
        for item in categories:
            lines.append(f"  - {_category_heading(item)}: {_category_detail(item)}")
        lines.append("  - These names describe the type of concern. They do not change the main result.")
    else:
        lines.append("  - No named concern was identified from the submitted communication.")
    lines.extend([
        "",
        "Verification",
        "  - " + _verification_line(investigation, "employer", "employer_verified", "Employer authenticity"),
        "  - " + _verification_line(investigation, "recruiter", "recruiter_verified", "Recruiter authority"),
        "  - " + _verification_line(investigation, "opportunity", "opportunity_verified", "Vacancy authenticity"),
        "",
        "1. Findings & Evidence",
    ])
    if dossier["evidence"]:
        for item in dossier["evidence"]:
            lines.append(f"  - Line {item['line']}: {item['reason']}")
    else:
        lines.append("  - No direct harmful demand matched by deterministic rules.")
    v2_signals = investigation.get("v2_review_signals") or []
    if dossier.get("review_signals") or v2_signals:
        lines.extend(["", "Other warning signs"])
        for item in dossier.get("review_signals") or []:
            lines.append(f"  - Line {item['line']}: {item['reason']}")
        for item in v2_signals:
            reason = item.get("reason", item.get("code", "Investigation signal"))
            excerpt = item.get("excerpt")
            lines.append(f"  - {reason}" + (f" Evidence: {excerpt}" if excerpt else ""))
    if investigation.get("unknowns"):
        lines.extend(["", "What remains unknown"])
        for unknown in investigation["unknowns"]:
            lines.append(f"  - {unknown}")

    lines.extend(["", "2. Statistical Classifier & Privacy Summary"])
    if dossier["ranking"]:
        r = dossier["ranking"]
        lines.append(
            f"  - Model: {r['model']} | Score: {r['uncalibrated_score']:.3f} "
            f"(Threshold: {r['review_threshold']:.3f}) | Flagged: {r['flagged_for_review']}"
        )
    elif dossier["ranking_skipped"]:
        lines.append(f"  - Classifier skipped: {dossier['ranking_skipped']}")
    priv = dossier.get("privacy_summary", {})
    lines.append(f"  - Locally masked identifiers: {priv.get('total_masked', 0)}")
    lines.append(f"  - Limitation: {dossier['limitation']}")

    if dossier["graph_typologies"] or dossier["graph_paths"]:
        lines.extend(["", "3. Knowledge Graph Typologies & Reasoning Paths"])
        for typ in dossier["graph_typologies"]:
            lines.append(f"  - Typology: {typ['label']} (score {typ['score']})")
        for path in dossier["graph_paths"]:
            lines.append(f"  - Path: {path}")

    if dossier["rag_guidance"]:
        lines.extend(["", "4. Cited Official Guidance (RAG)"])
        for g in dossier["rag_guidance"]:
            lines.append(f"  - {g['statement']}")
        lines.append("  Sources:")
        for src in dossier["rag_sources"]:
            lines.append(f"    [{src['citation_id']}] {src['title']} — {src['authority']} ({src['url']})")

    if dossier["checklist"]:
        lines.extend(["", "5. Investigator Verification Checklist"])
        for item in dossier["checklist"]:
            mark = "x" if item["done"] else " "
            lines.append(f"  [{mark}] {item['label']}")

    lines.extend(["", "6. Official Reporting Guidance (India)"])
    lines.append(f"  {dossier['india_guidance']}")
    for ch in dossier["official_reporting_channels"]:
        lines.append(f"  - {ch['name']} ({ch['url']}): {ch['when']}")
    return "\n".join(lines) + "\n"


def render_markdown_dossier(dossier: dict) -> str:
    lines = [
        "# Hirjo — Local Fraud Investigation Dossier",
        f"**Generated:** {dossier['generated_at_utc']}  ",
        f"**Result:** `{dossier['verdict']}`  ",
        f"**Recommended action:** {dossier['status_label']}",
        "",
        f"> **Disclaimer:** {dossier['limitation']}",
        "",
        "## What was found",
    ]
    investigation = dossier.get("investigation") or {}
    categories = investigation.get("categories") or []
    if categories:
        for item in categories:
            lines.append(f"- **{_category_heading(item)}**: {_category_detail(item)}")
        lines.append("- These names describe the type of concern. They do not change the main result.")
    else:
        lines.append("- No named concern was identified from the submitted communication.")
    lines.extend([
        "",
        "## Verification",
        "- " + _verification_line(investigation, "employer", "employer_verified", "Employer authenticity"),
        "- " + _verification_line(investigation, "recruiter", "recruiter_verified", "Recruiter authority"),
        "- " + _verification_line(investigation, "opportunity", "opportunity_verified", "Vacancy authenticity"),
        "",
        "## 1. Evidence & Rule Findings",
    ])
    if dossier["evidence"]:
        for item in dossier["evidence"]:
            lines.append(f"- **Line {item['line']}**: {item['reason']}")
    else:
        lines.append("- No direct harmful recruitment demand matched by deterministic rules.")

    v2_signals = investigation.get("v2_review_signals") or []
    if dossier.get("review_signals") or v2_signals:
        lines.extend(["", "## Other warning signs"])
        for item in dossier.get("review_signals") or []:
            lines.append(f"- **Line {item['line']}**: {item['reason']}")
        for item in v2_signals:
            reason = item.get("reason", item.get("code", "Investigation signal"))
            excerpt = item.get("excerpt")
            lines.append(f"- {reason}" + (f" Evidence: {excerpt}" if excerpt else ""))

    lines.extend(["", "## 2. Classifier & Privacy Safeguards"])
    if dossier["ranking"]:
        r = dossier["ranking"]
        lines.append(
            f"- **Model (`{r['model']}`):** score `{r['uncalibrated_score']:.3f}` "
            f"(validation threshold `{r['review_threshold']:.3f}`, flagged: `{r['flagged_for_review']}`)"
        )
    elif dossier["ranking_skipped"]:
        lines.append(f"- **Classifier skipped:** {dossier['ranking_skipped']}")
    lines.append(f"- **PII Masked Locally:** `{dossier.get('privacy_summary', {}).get('total_masked', 0)}` tokens")

    if dossier["graph_typologies"] or dossier["graph_paths"]:
        lines.extend(["", "## 3. Knowledge Graph Analysis"])
        for typ in dossier["graph_typologies"]:
            lines.append(f"- **Matched Typology:** {typ['label']} (Graph score `{typ['score']}`)")
        for path in dossier["graph_paths"]:
            lines.append(f"- `{path}`")

    if dossier["rag_guidance"]:
        lines.extend(["", "## 4. Cited Official Advisories"])
        for g in dossier["rag_guidance"]:
            lines.append(f"- {g['statement']}")
        lines.append("")
        for src in dossier["rag_sources"]:
            lines.append(f"- **[{src['citation_id']}]** {src['title']} — *{src['authority']}* ({src['url']})")

    if dossier["checklist"]:
        lines.extend(["", "## 5. Verification Checklist"])
        for item in dossier["checklist"]:
            mark = "x" if item["done"] else " "
            lines.append(f"- [{mark}] {item['label']}")

    lines.extend(["", "## 6. Official Reporting Guidance (India)"])
    for ch in dossier["official_reporting_channels"]:
        lines.append(f"- **{ch['name']}** ({ch['url']}): {ch['when']}")
    return "\n".join(lines) + "\n"


def render_pdf_dossier(dossier: dict) -> bytes:
    """Render a clean, printable redaction-safe PDF investigation dossier."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="Hirjo Investigation Dossier",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RSTitle", parent=styles["Heading1"], fontSize=18, textColor=colors.HexColor("#092F36"), spaceAfter=4
    )
    h2_style = ParagraphStyle(
        "RSH2", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#08645C"), spaceBefore=10, spaceAfter=4
    )
    body_style = ParagraphStyle(
        "RSBody", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=colors.HexColor("#1E293B")
    )
    muted_style = ParagraphStyle(
        "RSMuted", parent=styles["Normal"], fontSize=8.5, leading=11.5, textColor=colors.HexColor("#51696C")
    )

    def esc(val: str) -> str:
        return (
            str(val)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )

    story = [
        Paragraph("Hirjo — Fraud Investigation Dossier", title_style),
        Paragraph(
            f"Generated: {esc(dossier['generated_at_utc'])} &nbsp;|&nbsp; "
            f"Result: <b>{esc(dossier['verdict'])}</b><br/>"
            f"Recommended action: {esc(dossier['status_label'])}",
            body_style,
        ),
        Spacer(1, 4),
        Paragraph(f"<i>{esc(dossier['limitation'])}</i>", muted_style),
        Paragraph("What was found", h2_style),
    ]
    investigation = dossier.get("investigation") or {}
    categories = investigation.get("categories") or []
    if categories:
        for item in categories:
            story.append(Paragraph(
                f"&bull; <b>{esc(_category_heading(item))}</b>: {esc(_category_detail(item))}",
                body_style,
            ))
        story.append(Paragraph(
            "&bull; These names describe the type of concern. They do not change the main result.",
            body_style,
        ))
    else:
        story.append(Paragraph(
            "&bull; No named concern was identified from the submitted communication.",
            body_style,
        ))
    story.extend([
        Paragraph("Verification", h2_style),
        Paragraph("&bull; " + esc(_verification_line(investigation, "employer", "employer_verified", "Employer authenticity")), body_style),
        Paragraph("&bull; " + esc(_verification_line(investigation, "recruiter", "recruiter_verified", "Recruiter authority")), body_style),
        Paragraph("&bull; " + esc(_verification_line(investigation, "opportunity", "opportunity_verified", "Vacancy authenticity")), body_style),
        Paragraph("1. Evidence &amp; Privacy Summary", h2_style),
    ])

    if dossier["evidence"]:
        for item in dossier["evidence"]:
            story.append(
                Paragraph(
                    f"&bull; <b>Line {item['line']}</b>: {esc(item['reason'])}",
                    body_style,
                )
            )
    else:
        story.append(Paragraph("&bull; No direct harmful recruitment demand matched by deterministic rules.", body_style))

    v2_signals = investigation.get("v2_review_signals") or []
    if dossier.get("review_signals") or v2_signals:
        story.append(Paragraph("Other warning signs", h2_style))
        for item in dossier.get("review_signals") or []:
            story.append(
                Paragraph(
                    f"&bull; <b>Line {item['line']}</b>: {esc(item['reason'])}",
                    body_style,
                )
            )
        for item in v2_signals:
            reason = item.get("reason", item.get("code", "Investigation signal"))
            excerpt = item.get("excerpt")
            text = f"&bull; {esc(reason)}" + (f" Evidence: {esc(excerpt)}" if excerpt else "")
            story.append(Paragraph(text, body_style))

    priv = dossier.get("privacy_summary", {})
    story.append(
        Paragraph(
            f"&bull; Locally masked PII tokens before analysis/export: <b>{priv.get('total_masked', 0)}</b>",
            body_style,
        )
    )
    if dossier["ranking"]:
        r = dossier["ranking"]
        story.append(
            Paragraph(
                f"&bull; Advisory classifier (<b>{esc(r['model'])}</b>): score {r['uncalibrated_score']:.3f} "
                f"(threshold {r['review_threshold']:.3f}, flagged={r['flagged_for_review']})",
                body_style,
            )
        )

    if dossier["graph_typologies"]:
        story.append(Paragraph("2. Knowledge Graph Typologies &amp; Reasoning Paths", h2_style))
        for typ in dossier["graph_typologies"]:
            story.append(Paragraph(f"&bull; <b>{esc(typ['label'])}</b> (score {typ['score']})", body_style))
        for path in dossier["graph_paths"][:4]:
            story.append(Paragraph(f"&nbsp;&nbsp;{esc(path)}", muted_style))

    if dossier["rag_guidance"]:
        story.append(Paragraph("3. Cited Official Guidance", h2_style))
        for g in dossier["rag_guidance"]:
            story.append(Paragraph(f"&bull; {esc(g['statement'])}", body_style))
        rows = [["Citation", "Authority", "Title"]]
        for src in dossier["rag_sources"]:
            rows.append([esc(src["citation_id"]), esc(src["authority"]), esc(src["title"])])
        table = Table(rows, colWidths=[18 * mm, 62 * mm, 96 * mm])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8F4F2")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#092F36")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ])
        )
        story.extend([Spacer(1, 4), table])

    if dossier["checklist"]:
        story.append(Paragraph("4. Verification Checklist", h2_style))
        for item in dossier["checklist"]:
            box = "[DONE]" if item["done"] else "[PENDING]"
            story.append(Paragraph(f"&bull; <b>{box}</b> {esc(item['label'])}", body_style))

    story.append(Paragraph("5. Official Reporting Channels (India)", h2_style))
    for ch in dossier["official_reporting_channels"]:
        story.append(
            Paragraph(
                f"&bull; <b>{esc(ch['name'])}</b> ({esc(ch['url'])}): {esc(ch['when'])}",
                body_style,
            )
        )

    doc.build(story)
    return buffer.getvalue()


def export_dossier(report: dict, fmt: str = "json", checklist: list[dict] | None = None) -> tuple[bytes, str, str]:
    """Return (payload_bytes, mimetype, filename) for the requested export format."""
    dossier = build_dossier_payload(report, checklist=checklist)
    if fmt == "txt":
        return render_text_dossier(dossier).encode("utf-8"), "text/plain; charset=utf-8", "hirjo-dossier.txt"
    if fmt == "md":
        return render_markdown_dossier(dossier).encode("utf-8"), "text/markdown; charset=utf-8", "hirjo-dossier.md"
    if fmt == "pdf":
        return render_pdf_dossier(dossier), "application/pdf", "hirjo-dossier.pdf"
    if fmt == "json":
        return (
            (json.dumps(dossier, indent=2) + "\n").encode("utf-8"),
            "application/json; charset=utf-8",
            "hirjo-dossier.json",
        )
    raise ValueError(f"Unsupported export format: {fmt}")
