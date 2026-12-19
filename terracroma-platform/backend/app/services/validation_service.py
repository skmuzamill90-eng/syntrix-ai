"""Data Validation Service: checks missing values, duplicates, inconsistent units, impossible values, and year mismatches."""
import re
from app.core.database import DatabaseSession
from datetime import datetime
from typing import Any, Dict, List

from app.services.notification_service import create_notification


def validate_document_records(conn: DatabaseSession, document_id: int) -> List[Dict[str, Any]]:
    records = [
        dict(r)
        for r in conn.execute("SELECT * FROM extracted_records WHERE document_id = ?", (document_id,)).fetchall()
    ]
    doc = conn.execute("SELECT original_filename, financial_year FROM documents WHERE id = ?", (document_id,)).fetchone()
    doc_name = doc["original_filename"] if doc else f"Doc #{document_id}"
    doc_fy = doc["financial_year"] if doc else None

    findings: List[Dict[str, Any]] = []
    now = datetime.utcnow().isoformat()
    seen_keys = set()

    for rec in records:
        rec_issues: List[tuple[str, str, str, str]] = []  # (rule, severity, field, msg)

        # 1. Missing values
        if rec["actual_production"] is None:
            rec_issues.append(("missing_value", "warning", "actual_production", f"Missing actual production value for {rec['mine_name']} ({rec['financial_year']})."))
        if rec["mine_name"] == "Unknown Mine":
            rec_issues.append(("missing_value", "error", "mine_name", "Mine name could not be identified in extracted record."))

        # 2. Impossible values
        if rec["actual_production"] is not None and rec["actual_production"] < 0:
            rec_issues.append(("impossible_value", "error", "actual_production", f"Negative production value ({rec['actual_production']}) is impossible."))
        if rec["target_production"] is not None and rec["actual_production"] is not None and rec["target_production"] > 0:
            if rec["actual_production"] > rec["target_production"] * 5:
                rec_issues.append(("impossible_value", "warning", "actual_production", f"Actual production ({rec['actual_production']}) exceeds 5x target ({rec['target_production']})."))

        # 3. Inconsistent units
        if (rec["unit"] or "").strip().upper() not in {"MT", "MILLION TONNES"}:
            rec_issues.append(("inconsistent_unit", "warning", "unit", f"Non-standard unit '{rec['unit']}' detected (standard is MT)."))

        # 4. Year mismatch
        if doc_fy and rec["financial_year"] != "Unknown":
            if doc_fy not in rec["financial_year"] and rec["financial_year"] not in doc_fy:
                rec_issues.append(("year_mismatch", "warning", "financial_year", f"Record year '{rec['financial_year']}' differs from document metadata year '{doc_fy}'."))
        if rec["financial_year"] != "Unknown" and not re.match(r"^20\d{2}(-\d{2,4})?$", rec["financial_year"]):
            rec_issues.append(("invalid_year_format", "warning", "financial_year", f"Unusual financial year format '{rec['financial_year']}'."))

        # 5. Duplicate check within document
        dup_key = (rec["mine_name"].lower(), rec["financial_year"].lower(), rec["actual_production"])
        if dup_key in seen_keys:
            rec_issues.append(("duplicate_record", "warning", "mine_name", f"Duplicate record for {rec['mine_name']} ({rec['financial_year']})."))
        seen_keys.add(dup_key)

        status = "valid"
        if any(sev == "error" for _, sev, _, _ in rec_issues):
            status = "failed"
        elif rec_issues:
            status = "warning"

        conn.execute("UPDATE extracted_records SET validation_status = ? WHERE id = ?", (status, rec["id"]))

        for rule, sev, field, msg in rec_issues:
            cur = conn.execute(
                """
                INSERT INTO validation_results (document_id, record_id, rule_name, severity, message, field_name, resolved, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (document_id, rec["id"], rule, sev, msg, field, now),
            )
            findings.append({"id": cur.lastrowid, "rule_name": rule, "severity": sev, "field_name": field, "message": msg})

    if findings:
        create_notification(
            conn,
            alert_type="Validation Alert",
            severity="warning",
            title=f"Validation issues in {doc_name}",
            message=f"{len(findings)} validation issue(s) detected in {doc_name}.",
            related_entity_type="document",
            related_entity_id=document_id,
        )

    conn.commit()
    return findings
