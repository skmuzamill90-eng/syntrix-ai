import json
from app.core.database import DatabaseSession
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_current_user
from app.core.database import get_db
from app.schemas.api_schemas import ConflictResolveRequest

router = APIRouter(prefix="/intelligence", tags=["Data Intelligence"])


@router.get("/records")
def list_extracted_records(
    mine_name: Optional[str] = None,
    financial_year: Optional[str] = None,
    user=Depends(get_current_user),
    conn: DatabaseSession = Depends(get_db),
):
    sql = """
        SELECT r.*, d.original_filename AS filename
        FROM extracted_records r
        JOIN documents d ON d.id = r.document_id
        WHERE 1=1
    """
    params = []
    if mine_name:
        sql += " AND LOWER(r.mine_name) LIKE ?"
        params.append(f"%{mine_name.lower()}%")
    if financial_year:
        sql += " AND LOWER(r.financial_year) LIKE ?"
        params.append(f"%{financial_year.lower()}%")
    sql += " ORDER BY r.id DESC"

    rows = []
    for r in conn.execute(sql, params).fetchall():
        item = dict(r)
        item["geological_params"] = json.loads(item.pop("geological_params_json") or "{}")
        item["safety_info"] = json.loads(item.pop("safety_info_json") or "{}")
        item["equipment_info"] = json.loads(item.pop("equipment_info_json") or "{}")
        rows.append(item)
    return {"records": rows}


@router.get("/validations")
def list_validations(resolved: Optional[bool] = None, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    sql = """
        SELECT v.*, d.original_filename AS filename
        FROM validation_results v
        JOIN documents d ON d.id = v.document_id
        WHERE 1=1
    """
    params = []
    if resolved is not None:
        sql += " AND v.resolved = ?"
        params.append(1 if resolved else 0)
    sql += " ORDER BY v.id DESC"
    return {"validations": [dict(r) for r in conn.execute(sql, params).fetchall()]}


@router.post("/validations/{validation_id}/resolve")
def resolve_validation(validation_id: int, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    conn.execute("UPDATE validation_results SET resolved = 1 WHERE id = ?", (validation_id,))
    conn.commit()
    return {"resolved": True, "id": validation_id}


@router.get("/conflicts")
def list_conflicts(status: Optional[str] = None, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    sql = "SELECT * FROM data_conflicts WHERE 1=1"
    params = []
    if status:
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY id DESC"
    return {"conflicts": [dict(r) for r in conn.execute(sql, params).fetchall()]}


@router.post("/conflicts/{conflict_id}/resolve")
def resolve_conflict(
    conflict_id: int,
    req: ConflictResolveRequest,
    user=Depends(get_current_user),
    conn: DatabaseSession = Depends(get_db),
):
    row = conn.execute("SELECT * FROM data_conflicts WHERE id = ?", (conflict_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Conflict not found")
    conn.execute(
        """
        UPDATE data_conflicts
        SET status = 'resolved', verified_value = ?, verified_by = ?, resolution_notes = ?
        WHERE id = ?
        """,
        (req.verified_value, user["id"], req.resolution_notes, conflict_id),
    )
    conn.commit()
    return {"resolved": True, "id": conflict_id, "verified_value": req.verified_value}
