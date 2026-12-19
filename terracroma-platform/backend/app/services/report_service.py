"""Automated AI Report Generator (RAG + Groq + Matplotlib Charts + ReportLab PDF + python-docx DOCX)."""
import json
from app.core.database import DatabaseSession
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from docx import Document as DocxDocument
from docx.shared import Inches
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from xml.sax.saxutils import escape

from app.core.config import settings
from app.services.data_extraction_service import extract_company_production_table, normalize_to_mt
from app.services.groq_service import generate_grounded_response
from app.services.notification_service import create_notification
from app.services.retrieval_service import hybrid_search


def _build_chart(production_series: List[Dict[str, Any]], chart_path: Path, mine_filter: Optional[str]) -> bool:
    filtered = [
        r for r in production_series
        if (not mine_filter or mine_filter.lower() in r["mine_name"].lower())
        and (r["actual_mt"] is not None or r["target_mt"] is not None)
    ]
    if not filtered:
        return False

    labels = [f"{r['mine_name']}\n({r['financial_year']})" for r in filtered[:10]]
    actuals = [r["actual_mt"] or 0 for r in filtered[:10]]
    targets = [r["target_mt"] or 0 for r in filtered[:10]]

    fig, ax = plt.subplots(figsize=(7.2, 3.4), dpi=150)
    x = range(len(labels))
    width = 0.36
    ax.bar([i - width / 2 for i in x], targets, width=width, label="Target (MT)", color="#94a3b8")
    ax.bar([i + width / 2 for i in x], actuals, width=width, label="Actual (MT)", color="#0f766e")
    ax.set_ylabel("Production (Million Tonnes)")
    ax.set_title("Mining Production: Target vs Actual")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, fontsize=7.5, rotation=15, ha="right")
    ax.legend()
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    fig.savefig(str(chart_path))
    plt.close(fig)
    return True


def _get_production_rows(
    conn: DatabaseSession,
    source_document_id: Optional[int],
    mine_name: Optional[str],
    financial_year: Optional[str],
    source_filename: Optional[str],
) -> List[Dict[str, Any]]:
    sql = """
        SELECT r.mine_name, r.financial_year, r.target_production, r.actual_production,
               r.unit, r.page_number, r.sheet_name, d.original_filename
        FROM extracted_records r
        JOIN documents d ON d.id = r.document_id
        WHERE (r.target_production IS NOT NULL OR r.actual_production IS NOT NULL)
    """
    params: List[Any] = []
    if source_document_id is not None:
        sql += " AND r.document_id = ?"
        params.append(source_document_id)
    if mine_name:
        sql += " AND LOWER(r.mine_name) LIKE ?"
        params.append(f"%{mine_name.lower()}%")
    if financial_year:
        sql += " AND LOWER(r.financial_year) LIKE ?"
        params.append(f"%{financial_year.lower()}%")
    sql += " ORDER BY r.financial_year, r.mine_name, r.page_number, r.id"

    production_rows: List[Dict[str, Any]] = []
    for row in conn.execute(sql, params).fetchall():
        item = dict(row)
        item["target_mt"], _ = normalize_to_mt(item.pop("target_production"), item["unit"])
        item["actual_mt"], _ = normalize_to_mt(item.pop("actual_production"), item["unit"])
        production_rows.append(item)

    if source_document_id is not None and source_filename:
        pages = conn.execute(
            "SELECT page_number, sheet_name, raw_text, tables_json FROM extracted_text "
            "WHERE document_id = ? ORDER BY page_number",
            (source_document_id,),
        ).fetchall()
        existing = {
            (row["mine_name"], row["financial_year"], row["page_number"], row["actual_mt"], row["target_mt"])
            for row in production_rows
        }
        for page in pages:
            segment = {
                "page_number": page["page_number"],
                "sheet_name": page["sheet_name"],
                "raw_text": page["raw_text"],
                "tables": json.loads(page["tables_json"] or "[]"),
            }
            for record in extract_company_production_table(segment):
                if mine_name and mine_name.lower() not in record["mine_name"].lower():
                    continue
                if financial_year and financial_year.lower() not in record["financial_year"].lower():
                    continue
                target_mt, _ = normalize_to_mt(record["target_production"], record["unit"])
                actual_mt, _ = normalize_to_mt(record["actual_production"], record["unit"])
                key = (
                    record["mine_name"],
                    record["financial_year"],
                    record["page_number"],
                    actual_mt,
                    target_mt,
                )
                if key in existing:
                    continue
                existing.add(key)
                production_rows.append({
                    **record,
                    "original_filename": source_filename,
                    "target_mt": target_mt,
                    "actual_mt": actual_mt,
                })
        production_rows.sort(key=lambda row: (row["financial_year"], row["mine_name"], row["page_number"]))
    return production_rows


def _format_mt(value: Optional[float]) -> str:
    if value is None:
        return "Not extracted"
    return f"{value:,.4f}".rstrip("0").rstrip(".")


def _fallback_narrative(
    source_filename: Optional[str],
    production_rows: List[Dict[str, Any]],
    groq_error: Optional[str],
) -> str:
    source = f" from {source_filename}" if source_filename else " from the selected uploaded documents"
    lines = [f"Source-grounded findings{source}."]

    if production_rows:
        lines.append("Verified production figures extracted from the source:")
        for row in production_rows:
            target = _format_mt(row["target_mt"]) if row["target_mt"] is not None else "not extracted"
            actual = _format_mt(row["actual_mt"]) if row["actual_mt"] is not None else "not extracted"
            line = (
                f"- {row['mine_name']}, FY {row['financial_year']}: "
                f"actual {actual} million tonnes; target {target} million tonnes "
                f"[{row['original_filename']}, Page {row['page_number']}]."
            )
            if row["actual_mt"] is not None and row["target_mt"] and row["target_mt"] > 0:
                achievement = row["actual_mt"] / row["target_mt"] * 100
                line += f" Target achievement: {achievement:.1f}%."
            lines.append(line)
    else:
        lines.append(
            "No structured mine-level production figures were extracted from this source. "
            "This report does not infer or estimate production totals; see the cited source passages "
            "for the available document evidence."
        )

    if groq_error == "GROQ_API_KEY_NOT_CONFIGURED":
        lines.append("AI narrative was not generated because GROQ_API_KEY is not configured.")
    elif groq_error:
        lines.append(f"AI narrative was unavailable: {groq_error}")
    return "\n\n".join(lines)


def generate_report(
    conn: DatabaseSession,
    user_id: Optional[int],
    report_type: str,
    source_document_id: Optional[int] = None,
    title: Optional[str] = None,
    mine_name: Optional[str] = None,
    financial_year: Optional[str] = None,
    date_range: Optional[str] = None,
    parameters: Optional[List[str]] = None,
    custom_instructions: Optional[str] = None,
) -> Dict[str, Any]:
    params = parameters or ["production", "geology", "safety", "validation"]
    report_title = title or f"{report_type}" + (f" — {mine_name}" if mine_name else "") + (f" ({financial_year})" if financial_year else "")

    source_doc = None
    if source_document_id is not None:
        source_doc = conn.execute(
            "SELECT id, original_filename FROM documents WHERE id = ?",
            (source_document_id,),
        ).fetchone()
        if source_doc is None:
            raise ValueError(f"Source document {source_document_id} was not found.")

    query_str = (
        f"{report_type} mine-wise annual production actual achieved target output "
        f"overburden stripping ratio coal grade {mine_name or ''} {financial_year or ''} "
        f"{' '.join(params)} {custom_instructions or ''}"
    ).strip()
    chunks = hybrid_search(
        conn=conn,
        query=query_str,
        mine_name=mine_name,
        financial_year=financial_year,
        document_ids=[source_document_id] if source_document_id is not None else None,
        top_k=10,
    )
    chunks = [chunk for chunk in chunks if chunk["hybrid_score"] >= 0.2]

    prod_rows = _get_production_rows(
        conn,
        source_document_id,
        mine_name,
        financial_year,
        source_doc["original_filename"] if source_doc else None,
    )

    warning_sql = "SELECT rule_name, severity, message FROM validation_results WHERE resolved = 0"
    conflict_sql = (
        "SELECT mine_name, financial_year, doc_a_name, doc_a_value, doc_a_page, "
        "doc_b_name, doc_b_value, doc_b_page FROM data_conflicts WHERE status = 'open'"
    )
    scope_params: List[Any] = []
    if source_document_id is not None:
        warning_sql += " AND document_id = ?"
        conflict_sql += " AND (doc_a_id = ? OR doc_b_id = ?)"
        scope_params = [source_document_id]
    warning_sql += " ORDER BY id DESC LIMIT 10"
    warnings_rows = conn.execute(warning_sql, scope_params).fetchall()
    conflict_params = [source_document_id, source_document_id] if source_document_id is not None else []
    conflict_rows = conn.execute(conflict_sql, conflict_params).fetchall()

    validation_warnings = [f"[{w['severity'].upper()}] {w['message']}" for w in warnings_rows]
    for cf in conflict_rows:
        validation_warnings.append(
            f"[CONFLICT] {cf['mine_name']} ({cf['financial_year']}): {cf['doc_a_name']}={cf['doc_a_value']} vs {cf['doc_b_name']}={cf['doc_b_value']}"
        )

    # Generate narrative from only the selected source's retrieved evidence and verified figures.
    context_text = "\n\n".join(f"[{c['filename']}, Page {c['page_number']}] {c['content']}" for c in chunks)
    production_text = "\n".join(
        f"{row['mine_name']} | FY {row['financial_year']} | "
        f"Target: {row['target_mt']} million tonnes | Actual: {row['actual_mt']} million tonnes | "
        f"Source: {row['original_filename']}, Page {row['page_number']}"
        for row in prod_rows
    )
    llm_prompt = (
        f"Draft a formal executive {report_type} titled '{report_title}'.\n"
        f"Selected source document: {source_doc['original_filename'] if source_doc else 'All uploaded documents'}.\n"
        f"Requested parameters: {', '.join(params)}.\n"
        f"Date range: {date_range or 'All available periods'}.\n"
        f"Additional instructions: {custom_instructions or 'None'}.\n\n"
        f"VERIFIED STRUCTURED PRODUCTION RECORDS (do not change these values):\n"
        f"{production_text or 'No structured production records were extracted.'}\n\n"
        f"GROUNDED RETRIEVED EVIDENCE:\n{context_text or 'No documents retrieved.'}\n\n"
        f"VALIDATION & CONFLICT WARNINGS:\n" + ("\n".join(validation_warnings) if validation_warnings else "None.") +
        "\nDo not infer missing figures. Cite each fact with its source filename and page. "
        "If mine-level figures are absent, state that explicitly."
    )
    llm_res = generate_grounded_response(llm_prompt)
    if llm_res["used_llm"] and llm_res["text"]:
        narrative = llm_res["text"]
    else:
        narrative = _fallback_narrative(
            source_doc["original_filename"] if source_doc else None,
            prod_rows,
            llm_res["error"] if llm_res["error"] == "GROQ_API_KEY_NOT_CONFIGURED"
            else llm_res.get("error_message") or llm_res["error"],
        )

    # Create Chart
    uid = uuid.uuid4().hex[:8]
    chart_path = settings.REPORT_DIR / f"chart_{uid}.png"
    has_chart = _build_chart(prod_rows, chart_path, mine_name)

    # Export PDF (ReportLab)
    pdf_path = settings.REPORT_DIR / f"report_{uid}.pdf"
    source_filename = source_doc["original_filename"] if source_doc else None
    _write_pdf(pdf_path, report_title, report_type, narrative, prod_rows, validation_warnings, chunks, chart_path if has_chart else None, source_filename)

    # Export DOCX (python-docx)
    docx_path = settings.REPORT_DIR / f"report_{uid}.docx"
    _write_docx(docx_path, report_title, report_type, narrative, prod_rows, validation_warnings, chunks, chart_path if has_chart else None, source_filename)

    now = datetime.utcnow().isoformat()
    cur = conn.execute(
        """
        INSERT INTO reports (
            title, report_type, mine_name, financial_year, date_range, parameters_json,
            summary_text, pdf_path, docx_path, validation_warnings_json, created_by, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            report_title,
            report_type,
            mine_name,
            financial_year,
            date_range,
            json.dumps(params),
            narrative,
            str(pdf_path),
            str(docx_path),
            json.dumps(validation_warnings),
            user_id,
            now,
        ),
    )
    report_id = cur.lastrowid

    for c in chunks:
        conn.execute(
            "INSERT INTO report_sources (report_id, document_id, filename, page_number, excerpt) VALUES (?, ?, ?, ?, ?)",
            (report_id, c["document_id"], c["filename"], c["page_number"], c["content"][:300]),
        )

    create_notification(
        conn,
        alert_type="Report Alert",
        severity="info",
        title=f"Report Generated: {report_title}",
        message=f"Requested {report_type} has been generated in PDF and DOCX formats.",
        related_entity_type="report",
        related_entity_id=report_id,
    )
    conn.commit()

    return {
        "id": report_id,
        "title": report_title,
        "report_type": report_type,
        "summary_text": narrative,
        "validation_warnings": validation_warnings,
        "sources_count": len(chunks),
        "pdf_url": f"/api/reports/{report_id}/download?format=pdf",
        "docx_url": f"/api/reports/{report_id}/download?format=docx",
        "created_at": now,
    }


def _write_pdf(
    pdf_path: Path,
    title: str,
    report_type: str,
    narrative: str,
    prod_rows: List[Dict[str, Any]],
    warnings: List[str],
    chunks: List[Dict[str, Any]],
    chart_path: Optional[Path],
    source_filename: Optional[str],
):
    doc = SimpleDocTemplate(str(pdf_path), pagesize=A4, leftMargin=42, rightMargin=42, topMargin=42, bottomMargin=42)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"<b>SYNTRIX — AI-Powered Mining Intelligence</b>", styles["Normal"]),
        Spacer(1, 6),
        Paragraph(title, styles["Title"]),
        Paragraph(f"Report Type: {report_type} | Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}", styles["Italic"]),
        Paragraph(f"Source Document: {escape(source_filename) if source_filename else 'All uploaded documents'}", styles["Normal"]),
        Spacer(1, 14),
        Paragraph("Executive Findings & Grounded Analysis", styles["Heading2"]),
    ]
    for para in narrative.split("\n\n"):
        clean = para.strip().replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if clean:
            story.append(Paragraph(clean.replace("\n", "<br/>"), styles["Normal"]))
            story.append(Spacer(1, 6))

    if chart_path and chart_path.exists():
        story.append(Spacer(1, 10))
        story.append(Paragraph("Production Performance Chart", styles["Heading2"]))
        story.append(RLImage(str(chart_path), width=460, height=220))

    if prod_rows:
        story.append(Spacer(1, 12))
        story.append(Paragraph("Verified Extracted Production Data", styles["Heading2"]))
        table_data = [["Mine / Metric", "Year", "Target (million tonnes)", "Actual (million tonnes)", "Source / Page"]] + [
            [
                escape(str(r["mine_name"])),
                escape(str(r["financial_year"])),
                _format_mt(r["target_mt"]),
                _format_mt(r["actual_mt"]),
                Paragraph(f"{escape(r['original_filename'])}, p. {r['page_number']}", styles["BodyText"]),
            ]
            for r in prod_rows[:15]
        ]
        t = Table(table_data, hAlign="LEFT")
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                ]
            )
        )
        story.append(t)

    if warnings:
        story.append(Spacer(1, 12))
        story.append(Paragraph("Validation & Conflict Warnings", styles["Heading2"]))
        for w in warnings[:10]:
            story.append(Paragraph(f"• {escape(w)}", styles["Normal"]))

    if chunks:
        story.append(Spacer(1, 12))
        story.append(Paragraph("Source Evidence References", styles["Heading2"]))
        for c in chunks[:8]:
            story.append(Paragraph(
                f"• {escape(c['filename'])} (Page {c['page_number']}): {escape(c['content'][:500])}",
                styles["Normal"],
            ))

    doc.build(story)


def _write_docx(
    docx_path: Path,
    title: str,
    report_type: str,
    narrative: str,
    prod_rows: List[Dict[str, Any]],
    warnings: List[str],
    chunks: List[Dict[str, Any]],
    chart_path: Optional[Path],
    source_filename: Optional[str],
):
    doc = DocxDocument()
    doc.add_heading(title, level=0)
    doc.add_paragraph(f"Report Type: {report_type} | Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    doc.add_paragraph(f"Source Document: {source_filename or 'All uploaded documents'}")

    doc.add_heading("Executive Findings & Grounded Analysis", level=1)
    for para in narrative.split("\n\n"):
        if para.strip():
            doc.add_paragraph(para.strip())

    if chart_path and chart_path.exists():
        doc.add_heading("Production Performance Chart", level=1)
        doc.add_picture(str(chart_path), width=Inches(6.0))

    if prod_rows:
        doc.add_heading("Verified Extracted Production Data", level=1)
        tbl = doc.add_table(rows=1, cols=5)
        hdr = tbl.rows[0].cells
        hdr[0].text, hdr[1].text, hdr[2].text, hdr[3].text, hdr[4].text = (
            "Mine / Metric", "Year", "Target (million tonnes)", "Actual (million tonnes)", "Source / Page"
        )
        for r in prod_rows[:15]:
            row_cells = tbl.add_row().cells
            row_cells[0].text = str(r["mine_name"])
            row_cells[1].text = str(r["financial_year"])
            row_cells[2].text = _format_mt(r["target_mt"])
            row_cells[3].text = _format_mt(r["actual_mt"])
            row_cells[4].text = f"{r['original_filename']}, p. {r['page_number']}"

    if warnings:
        doc.add_heading("Validation & Conflict Warnings", level=1)
        for w in warnings[:10]:
            doc.add_paragraph(w, style="List Bullet")

    if chunks:
        doc.add_heading("Source Evidence References", level=1)
        for c in chunks[:8]:
            doc.add_paragraph(f"{c['filename']} (Page {c['page_number']}): {c['content'][:160]}...", style="List Bullet")

    doc.save(str(docx_path))
