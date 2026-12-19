import json
from app.core.database import DatabaseSession
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from app.api.deps import get_current_user
from app.core.database import get_db
from app.schemas.api_schemas import ReportGenerateRequest
from app.services.report_service import generate_report

router = APIRouter(prefix="/reports", tags=["Automated Reports"])


@router.post("/generate")
def create_report(req: ReportGenerateRequest, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    if req.source_document_id is not None:
        source = conn.execute(
            "SELECT id, status FROM documents WHERE id = ?",
            (req.source_document_id,),
        ).fetchone()
        if source is None:
            raise HTTPException(status_code=404, detail="Source document not found.")
        if source["status"] != "processed":
            raise HTTPException(status_code=409, detail="Source document has not finished processing.")
    return generate_report(
        conn=conn,
        user_id=user["id"],
        report_type=req.report_type,
        source_document_id=req.source_document_id,
        title=req.title,
        mine_name=req.mine_name,
        financial_year=req.financial_year,
        date_range=req.date_range,
        parameters=req.parameters,
        custom_instructions=req.custom_instructions,
    )


@router.get("")
def list_reports(user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    rows = []
    for r in conn.execute("SELECT * FROM reports ORDER BY id DESC").fetchall():
        item = dict(r)
        item["parameters"] = json.loads(item.pop("parameters_json") or "{}")
        item["validation_warnings"] = json.loads(item.pop("validation_warnings_json") or "[]")
        item["pdf_url"] = f"/api/reports/{item['id']}/download?format=pdf"
        item["docx_url"] = f"/api/reports/{item['id']}/download?format=docx"
        rows.append(item)
    return {"reports": rows}


@router.get("/{report_id}/download")
def download_report(report_id: int, format: str = "pdf", user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    row = conn.execute("SELECT title, pdf_path, docx_path FROM reports WHERE id = ?", (report_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Report not found")
    fmt = format.lower()
    if fmt == "docx":
        p = Path(row["docx_path"])
        media = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ext = "docx"
    else:
        p = Path(row["pdf_path"])
        media = "application/pdf"
        ext = "pdf"
    if not p.exists():
        raise HTTPException(status_code=404, detail="Generated report file not found on disk")
    safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in row["title"])[:60]
    return FileResponse(path=str(p), media_type=media, filename=f"{safe_name}.{ext}")
