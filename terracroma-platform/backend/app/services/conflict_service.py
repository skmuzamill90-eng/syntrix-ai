"""Cross-Document Data Conflict Detection Service (never silently resolves conflicts)."""
from app.core.database import DatabaseSession
from datetime import datetime
from typing import Any, Dict, List

from app.services.data_extraction_service import normalize_to_mt
from app.services.notification_service import create_notification


def detect_conflicts_for_document(conn: DatabaseSession, document_id: int) -> List[Dict[str, Any]]:
    new_recs = [
        dict(r)
        for r in conn.execute(
            """
            SELECT r.*, d.original_filename
            FROM extracted_records r
            JOIN documents d ON d.id = r.document_id
            WHERE r.document_id = ? AND r.actual_production IS NOT NULL
            """,
            (document_id,),
        ).fetchall()
    ]

    detected: List[Dict[str, Any]] = []
    now = datetime.utcnow().isoformat()

    for rec in new_recs:
        new_mt, _ = normalize_to_mt(rec["actual_production"], rec["unit"])
        existing_recs = [
            dict(r)
            for r in conn.execute(
                """
                SELECT r.*, d.original_filename
                FROM extracted_records r
                JOIN documents d ON d.id = r.document_id
                WHERE r.document_id != ?
                  AND LOWER(r.mine_name) = LOWER(?)
                  AND LOWER(r.financial_year) = LOWER(?)
                  AND r.actual_production IS NOT NULL
                """,
                (document_id, rec["mine_name"], rec["financial_year"]),
            ).fetchall()
        ]

        for ex in existing_recs:
            ex_mt, _ = normalize_to_mt(ex["actual_production"], ex["unit"])
            if new_mt is not None and ex_mt is not None and abs(new_mt - ex_mt) > 0.01:
                # Avoid duplicate conflict entries for same pair
                already = conn.execute(
                    """
                    SELECT id FROM data_conflicts
                    WHERE LOWER(mine_name) = LOWER(?) AND LOWER(financial_year) = LOWER(?)
                      AND ((doc_a_id = ? AND doc_b_id = ?) OR (doc_a_id = ? AND doc_b_id = ?))
                    """,
                    (rec["mine_name"], rec["financial_year"], ex["document_id"], rec["document_id"], rec["document_id"], ex["document_id"]),
                ).fetchone()
                if already:
                    continue

                val_a = f"{ex['actual_production']} {ex['unit']}"
                val_b = f"{rec['actual_production']} {rec['unit']}"
                cur = conn.execute(
                    """
                    INSERT INTO data_conflicts (
                        mine_name, financial_year, field_name,
                        doc_a_id, doc_a_name, doc_a_value, doc_a_page,
                        doc_b_id, doc_b_name, doc_b_value, doc_b_page,
                        status, created_at
                    ) VALUES (?, ?, 'actual_production', ?, ?, ?, ?, ?, ?, ?, ?, 'open', ?)
                    """,
                    (
                        rec["mine_name"],
                        rec["financial_year"],
                        ex["document_id"],
                        ex["original_filename"],
                        val_a,
                        ex["page_number"],
                        rec["document_id"],
                        rec["original_filename"],
                        val_b,
                        rec["page_number"],
                        now,
                    ),
                )
                conflict_id = cur.lastrowid
                detected.append(
                    {
                        "id": conflict_id,
                        "mine_name": rec["mine_name"],
                        "financial_year": rec["financial_year"],
                        "doc_a_name": ex["original_filename"],
                        "doc_a_value": val_a,
                        "doc_b_name": rec["original_filename"],
                        "doc_b_value": val_b,
                    }
                )
                create_notification(
                    conn,
                    alert_type="Data Conflict Alert",
                    severity="error",
                    title=f"Data Conflict: {rec['mine_name']} ({rec['financial_year']})",
                    message=f"Conflicting production values detected: {ex['original_filename']} ({val_a}) vs {rec['original_filename']} ({val_b}). Manual verification required.",
                    related_entity_type="conflict",
                    related_entity_id=conflict_id,
                )

    conn.commit()
    return detected
