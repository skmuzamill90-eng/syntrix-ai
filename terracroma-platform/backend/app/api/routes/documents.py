import hashlib
import json
import logging
import os
import re
from app.core.database import DatabaseSession
import uuid
from pathlib import Path
from time import perf_counter
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.services.document_service import (
    delete_document_and_vectors,
    enqueue_document_processing,
    register_uploaded_document,
    retry_document_processing,
)

router = APIRouter(prefix="/documents", tags=["Documents"])
logger = logging.getLogger(__name__)


@router.post("/upload")
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    mine_name: Optional[str] = Form(None),
    financial_year: Optional[str] = Form(None),
    category: str = Form("General"),
    user=Depends(get_current_user),
    conn: DatabaseSession = Depends(get_db),
):
    request_started = perf_counter()
    original_filename = Path((file.filename or "document.pdf").replace("\\", "/")).name[:255]
    safe_filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", original_filename).strip(" .")
    if not safe_filename:
        raise HTTPException(status_code=400, detail="A valid filename is required.")
    extension = Path(original_filename).suffix.lower()
    if extension not in settings.ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"File type '{extension}' is not supported. Allowed: {sorted(settings.ALLOWED_EXTENSIONS)}",
        )

    stored_name = f"{uuid.uuid4().hex}_{safe_filename}"
    temp_path = settings.UPLOAD_DIR / f".{stored_name}.uploading"
    file_path = settings.UPLOAD_DIR / stored_name
    file_hash = hashlib.sha256()
    file_size_bytes = 0
    save_started = perf_counter()
    try:
        with temp_path.open("xb") as destination:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                file_size_bytes += len(chunk)
                if file_size_bytes > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds maximum size of {settings.MAX_FILE_SIZE_MB} MB.",
                    )
                file_hash.update(chunk)
                destination.write(chunk)
        if file_size_bytes == 0:
            raise HTTPException(status_code=400, detail="Empty files cannot be uploaded.")
        os.replace(temp_path, file_path)
        logger.info(
            "document_upload_stage stage=file_save duration_ms=%.2f file_size_bytes=%s",
            (perf_counter() - save_started) * 1000,
            file_size_bytes,
        )
        registration_started = perf_counter()
        result = register_uploaded_document(
            conn=conn,
            stored_name=stored_name,
            original_filename=original_filename,
            file_path=file_path,
            file_size_bytes=file_size_bytes,
            file_hash=file_hash.hexdigest(),
            mine_name=mine_name,
            financial_year=financial_year,
            category=category,
            uploaded_by=user["id"],
        )
        logger.info(
            "document_upload_stage stage=registration duration_ms=%.2f duplicate=%s",
            (perf_counter() - registration_started) * 1000,
            result["duplicate"],
        )
        if result["duplicate"]:
            file_path.unlink(missing_ok=True)
        else:
            background_tasks.add_task(enqueue_document_processing, result["document_id"])
        logger.info(
            "document_upload_stage stage=handler_total duration_ms=%.2f document_id=%s",
            (perf_counter() - request_started) * 1000,
            result["document_id"],
        )
        return result
    except HTTPException:
        temp_path.unlink(missing_ok=True)
        file_path.unlink(missing_ok=True)
        raise
    except ValueError as exc:
        temp_path.unlink(missing_ok=True)
        file_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        temp_path.unlink(missing_ok=True)
        file_path.unlink(missing_ok=True)
        logger.exception("Document upload registration failed.")
        raise HTTPException(status_code=500, detail="Document upload could not be saved.") from exc
    finally:
        await file.close()


@router.get("")
def list_documents(
    mine_name: Optional[str] = None,
    financial_year: Optional[str] = None,
    category: Optional[str] = None,
    user=Depends(get_current_user),
    conn: DatabaseSession = Depends(get_db),
):
    started = perf_counter()
    sql = """
        SELECT d.*, m.topics_json, m.keywords_json, m.summary,
               COALESCE(c.chunk_count, 0) AS chunk_count,
               COALESCE(r.record_count, 0) AS record_count
        FROM documents d
        LEFT JOIN document_metadata m ON m.document_id = d.id
        LEFT JOIN (
            SELECT document_id, COUNT(*) AS chunk_count
            FROM chunk_metadata GROUP BY document_id
        ) c ON c.document_id = d.id
        LEFT JOIN (
            SELECT document_id, COUNT(*) AS record_count
            FROM extracted_records GROUP BY document_id
        ) r ON r.document_id = d.id
        WHERE 1=1
    """
    params = []
    if mine_name:
        sql += " AND LOWER(COALESCE(d.mine_name, '')) LIKE ?"
        params.append(f"%{mine_name.lower()}%")
    if financial_year:
        sql += " AND LOWER(COALESCE(d.financial_year, '')) LIKE ?"
        params.append(f"%{financial_year.lower()}%")
    if category:
        sql += " AND LOWER(COALESCE(d.category, '')) LIKE ?"
        params.append(f"%{category.lower()}%")
    sql += " ORDER BY d.id DESC"

    rows = []
    for r in conn.execute(sql, params).fetchall():
        item = dict(r)
        item["topics"] = json.loads(item.pop("topics_json") or "[]")
        item["keywords"] = json.loads(item.pop("keywords_json") or "[]")
        rows.append(item)
    logger.info(
        "document_api stage=list duration_ms=%.2f document_count=%s",
        (perf_counter() - started) * 1000,
        len(rows),
    )
    return {"documents": rows}


@router.get("/{document_id}/status")
def get_document_status(document_id: int, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    started = perf_counter()
    row = conn.execute(
        """
        SELECT id, filename, original_filename, file_size_bytes, file_hash, status,
               processing_progress, processing_error, ocr_applied, page_count, created_at
        FROM documents WHERE id = ?
        """,
        (document_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Document not found")
    logger.info(
        "document_api stage=status duration_ms=%.2f document_id=%s",
        (perf_counter() - started) * 1000,
        document_id,
    )
    return {"document": dict(row)}


@router.get("/{document_id}/pages")
def get_document_pages(
    document_id: int,
    offset: int = 0,
    limit: int = 10,
    user=Depends(get_current_user),
    conn: DatabaseSession = Depends(get_db),
):
    started = perf_counter()
    if offset < 0 or limit < 1 or limit > 50:
        raise HTTPException(status_code=400, detail="Page offset or limit is invalid.")
    if not conn.execute("SELECT id FROM documents WHERE id = ?", (document_id,)).fetchone():
        raise HTTPException(status_code=404, detail="Document not found")
    pages = [
        dict(page)
        for page in conn.execute(
            """
            SELECT page_number, sheet_name, row_range, extraction_method, raw_text
            FROM extracted_text
            WHERE document_id = ?
            ORDER BY page_number
            LIMIT ? OFFSET ?
            """,
            (document_id, limit + 1, offset),
        ).fetchall()
    ]
    has_more = len(pages) > limit
    pages = pages[:limit]
    logger.info(
        "document_api stage=pages duration_ms=%.2f document_id=%s pages_returned=%s",
        (perf_counter() - started) * 1000,
        document_id,
        len(pages),
    )
    return {"pages": pages, "has_more": has_more, "next_offset": offset + len(pages)}


@router.post("/{document_id}/retry")
def retry_document(
    document_id: int,
    background_tasks: BackgroundTasks,
    user=Depends(get_current_user),
    conn: DatabaseSession = Depends(get_db),
):
    try:
        if not retry_document_processing(conn, document_id):
            raise HTTPException(status_code=404, detail="Document not found")
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    background_tasks.add_task(enqueue_document_processing, document_id)
    return {"document_id": document_id, "status": "uploaded", "processing_progress": 0}


@router.get("/{document_id}")
def get_document_detail(document_id: int, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    doc = conn.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    meta = conn.execute("SELECT * FROM document_metadata WHERE document_id = ?", (document_id,)).fetchone()
    pages = [dict(p) for p in conn.execute("SELECT page_number, sheet_name, row_range, extraction_method, raw_text FROM extracted_text WHERE document_id = ? ORDER BY page_number", (document_id,)).fetchall()]
    return {"document": dict(doc), "metadata": dict(meta) if meta else {}, "pages": pages}


@router.delete("/{document_id}")
def delete_document(document_id: int, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    ok = delete_document_and_vectors(conn, document_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"deleted": True, "document_id": document_id}
