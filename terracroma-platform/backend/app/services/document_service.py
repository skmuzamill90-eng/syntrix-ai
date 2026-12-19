"""Document registration, background ingestion, and storage maintenance."""
import hashlib
import json
import logging
from app.core.database import DatabaseSession
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from time import perf_counter
from typing import Any, Dict, Optional

from app.core.config import settings
from app.core.database import get_raw_conn
from app.services.chunking_service import chunk_segments
from app.services.conflict_service import detect_conflicts_for_document
from app.services.data_extraction_service import extract_structured_records, normalize_to_mt
from app.services.embedding_service import embed_texts
from app.services.extraction_service import extract_document
from app.services.faiss_service import vector_store
from app.services.notification_service import create_notification
from app.services.validation_service import validate_document_records
from app.services.wordcloud_service import classify_topics, extract_top_keywords


logger = logging.getLogger(__name__)
_DOCUMENT_EXECUTOR = ThreadPoolExecutor(max_workers=1, thread_name_prefix="syntrix-document")
_DOCUMENT_JOBS_LOCK = threading.Lock()
_DOCUMENT_REGISTRATION_LOCK = threading.Lock()
_PENDING_DOCUMENT_JOBS: set[int] = set()


def register_uploaded_document(
    conn: DatabaseSession,
    stored_name: str,
    original_filename: str,
    file_path: Path,
    file_size_bytes: int,
    file_hash: str,
    mine_name: Optional[str] = None,
    financial_year: Optional[str] = None,
    category: str = "General",
    uploaded_by: Optional[int] = None,
) -> Dict[str, Any]:
    with _DOCUMENT_REGISTRATION_LOCK:
        return _register_uploaded_document(
            conn,
            stored_name,
            original_filename,
            file_path,
            file_size_bytes,
            file_hash,
            mine_name,
            financial_year,
            category,
            uploaded_by,
        )


def _register_uploaded_document(
    conn: DatabaseSession,
    stored_name: str,
    original_filename: str,
    file_path: Path,
    file_size_bytes: int,
    file_hash: str,
    mine_name: Optional[str],
    financial_year: Optional[str],
    category: str,
    uploaded_by: Optional[int],
) -> Dict[str, Any]:
    ext = Path(original_filename).suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise ValueError(f"File type '{ext}' is not supported. Allowed: {sorted(settings.ALLOWED_EXTENSIONS)}")
    if file_size_bytes > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise ValueError(f"File exceeds maximum size of {settings.MAX_FILE_SIZE_MB} MB.")

    existing = conn.execute(
        """
        SELECT id, filename, original_filename, file_size_bytes, file_hash, status,
               processing_progress, processing_error, created_at
        FROM documents WHERE file_hash = ? ORDER BY id LIMIT 1
        """,
        (file_hash,),
    ).fetchone()
    if existing:
        result = dict(existing)
        result["document_id"] = result.pop("id")
        result["duplicate"] = True
        return result

    created_at = datetime.utcnow().isoformat()
    started = perf_counter()
    cursor = conn.execute(
        """
        INSERT INTO documents (
            filename, original_filename, file_path, file_type, file_size_bytes,
            file_hash, mine_name, financial_year, category, status, ocr_applied,
            page_count, processing_progress, processing_error, uploaded_by, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'uploaded', 0, 0, 0, NULL, ?, ?)
        """,
        (
            stored_name,
            original_filename,
            str(file_path),
            ext.lstrip("."),
            file_size_bytes,
            file_hash,
            mine_name,
            financial_year,
            category,
            uploaded_by,
            created_at,
        ),
    )
    document_id = cursor.lastrowid
    conn.execute(
        """
        INSERT INTO document_metadata (document_id, title, subsidiary, summary, topics_json, keywords_json)
        VALUES (?, ?, 'CMPDI/CIL', '', '[]', '[]')
        """,
        (document_id, original_filename),
    )
    conn.commit()
    logger.info(
        "document_stage document_id=%s stage=db_registration duration_ms=%.2f",
        document_id,
        (perf_counter() - started) * 1000,
    )
    return {
        "document_id": document_id,
        "filename": original_filename,
        "original_filename": original_filename,
        "file_size_bytes": file_size_bytes,
        "file_hash": file_hash,
        "status": "uploaded",
        "processing_progress": 0,
        "processing_error": None,
        "created_at": created_at,
        "duplicate": False,
    }


def _set_processing_status(
    conn: DatabaseSession,
    document_id: int,
    status: str,
    progress: int,
    error: Optional[str] = None,
):
    conn.execute(
        "UPDATE documents SET status = ?, processing_progress = ?, processing_error = ? WHERE id = ?",
        (status, progress, error, document_id),
    )
    conn.commit()


def _clear_processing_artifacts(conn: DatabaseSession, document_id: int):
    vector_store.delete_document(document_id)
    conn.execute("DELETE FROM data_conflicts WHERE doc_a_id = ? OR doc_b_id = ?", (document_id, document_id))
    conn.execute("DELETE FROM validation_results WHERE document_id = ?", (document_id,))
    conn.execute("DELETE FROM extracted_records WHERE document_id = ?", (document_id,))
    conn.execute("DELETE FROM chunk_metadata WHERE document_id = ?", (document_id,))
    conn.execute("DELETE FROM extracted_text WHERE document_id = ?", (document_id,))
    conn.execute("DELETE FROM document_metadata WHERE document_id = ?", (document_id,))
    conn.commit()


def process_registered_document(conn: DatabaseSession, document_id: int) -> Dict[str, Any]:
    document = conn.execute(
        """
        SELECT id, filename, original_filename, file_path, mine_name, financial_year, category, status
        FROM documents WHERE id = ?
        """,
        (document_id,),
    ).fetchone()
    if not document:
        raise ValueError(f"Document {document_id} was not found.")
    if document["status"] == "processed":
        return {"document_id": document_id, "status": "processed"}

    _clear_processing_artifacts(conn, document_id)
    _set_processing_status(conn, document_id, "extracting", 5)

    extraction_state = {"last_progress": 0, "last_status": "extracting", "ocr_seen": False}

    def report_extraction_progress(stage: str, current: int, total: int):
        if stage == "ocr_processing":
            extraction_state["ocr_seen"] = True
        status = "ocr_processing" if extraction_state["ocr_seen"] else "extracting"
        progress = 5 + round(45 * current / max(total, 1))
        if (
            status != extraction_state["last_status"]
            or progress - extraction_state["last_progress"] >= 5
            or current >= total
        ):
            _set_processing_status(conn, document_id, status, progress)
            extraction_state["last_status"] = status
            extraction_state["last_progress"] = progress

    extraction_started = perf_counter()
    segments, ocr_applied = extract_document(
        Path(document["file_path"]),
        progress_callback=report_extraction_progress,
    )
    logger.info(
        "document_stage document_id=%s stage=extraction duration_ms=%.2f pages=%s ocr_applied=%s",
        document_id,
        (perf_counter() - extraction_started) * 1000,
        len(segments),
        ocr_applied,
    )
    ocr_ms = sum(float(segment.get("_ocr_duration_ms", 0)) for segment in segments)
    if ocr_applied:
        logger.info("document_stage document_id=%s stage=ocr duration_ms=%.2f", document_id, ocr_ms)

    db_started = perf_counter()
    full_text_parts = []
    extracted_text_rows = []
    for segment in segments:
        extracted_text_rows.append(
            (
                document_id,
                segment["page_number"],
                segment.get("sheet_name"),
                segment.get("row_range"),
                segment["extraction_method"],
                segment["raw_text"],
                json.dumps(segment.get("tables") or []),
            ),
        )
        if segment["raw_text"]:
            full_text_parts.append(segment["raw_text"])
    insert_extracted_text = """
        INSERT INTO extracted_text (
            document_id, page_number, sheet_name, row_range, extraction_method, raw_text, tables_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    for batch_start in range(0, len(extracted_text_rows), 100):
        conn.executemany(insert_extracted_text, extracted_text_rows[batch_start:batch_start + 100])
    conn.commit()
    text_db_ms = (perf_counter() - db_started) * 1000

    combined_text = "\n\n".join(full_text_parts)
    metadata_started = perf_counter()
    topics = classify_topics(combined_text)
    keywords = [item["term"] for item in extract_top_keywords(combined_text, top_n=12)]
    conn.execute(
        """
        INSERT INTO document_metadata (document_id, title, subsidiary, summary, topics_json, keywords_json)
        VALUES (?, ?, 'CMPDI/CIL', ?, ?, ?)
        """,
        (
            document_id,
            document["original_filename"],
            combined_text[:500],
            json.dumps(topics),
            json.dumps(keywords),
        ),
    )
    conn.commit()
    logger.info(
        "document_stage document_id=%s stage=metadata duration_ms=%.2f extracted_text_db_ms=%.2f",
        document_id,
        (perf_counter() - metadata_started) * 1000,
        text_db_ms,
    )

    _set_processing_status(conn, document_id, "extracting", 55)
    extracted_records = extract_structured_records(
        conn,
        document_id,
        segments,
        default_mine=document["mine_name"],
        default_fy=document["financial_year"],
    )
    validation_issues = validate_document_records(conn, document_id)
    conflicts = detect_conflicts_for_document(conn, document_id)
    _check_production_decline_alerts(conn, extracted_records)

    chunk_started = perf_counter()
    chunks = chunk_segments(
        document_id=document_id,
        segments=segments,
        mine_name=document["mine_name"],
        financial_year=document["financial_year"],
        category=document["category"],
    )
    logger.info(
        "document_stage document_id=%s stage=chunking duration_ms=%.2f chunks=%s",
        document_id,
        (perf_counter() - chunk_started) * 1000,
        len(chunks),
    )

    if chunks:
        _set_processing_status(conn, document_id, "generating_embeddings", 70)
        embedding_started = perf_counter()
        vectors = embed_texts([chunk["content"] for chunk in chunks], batch_size=16)
        logger.info(
            "document_stage document_id=%s stage=embeddings duration_ms=%.2f vectors=%s",
            document_id,
            (perf_counter() - embedding_started) * 1000,
            len(vectors),
        )

        _set_processing_status(conn, document_id, "indexing", 90)
        index_started = perf_counter()
        try:
            vector_ids = vector_store.add_chunks(vectors, chunks)
            chunk_rows = [
                (
                    chunk["chunk_uid"],
                    document_id,
                    chunk["chunk_index"],
                    chunk["page_number"],
                    chunk.get("sheet_name"),
                    chunk.get("row_ref"),
                    chunk.get("mine_name"),
                    chunk.get("financial_year"),
                    chunk.get("category"),
                    chunk["content"],
                    chunk["token_count"],
                    vector_id,
                )
                for chunk, vector_id in zip(chunks, vector_ids)
            ]
            insert_chunks = """
                    INSERT INTO chunk_metadata (
                        chunk_uid, document_id, chunk_index, page_number, sheet_name,
                        row_ref, mine_name, financial_year, category, content, token_count, faiss_vector_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """
            for batch_start in range(0, len(chunk_rows), 100):
                conn.executemany(insert_chunks, chunk_rows[batch_start:batch_start + 100])
            conn.commit()
        except Exception:
            vector_store.delete_document(document_id)
            raise
        logger.info(
            "document_stage document_id=%s stage=faiss_index duration_ms=%.2f vectors=%s",
            document_id,
            (perf_counter() - index_started) * 1000,
            len(vector_ids),
        )

    finalize_started = perf_counter()
    conn.execute(
        """
        UPDATE documents
        SET status = 'processed', processing_progress = 100, processing_error = NULL,
            ocr_applied = ?, page_count = ?
        WHERE id = ?
        """,
        (1 if ocr_applied else 0, len(segments), document_id),
    )
    conn.commit()
    logger.info(
        "document_stage document_id=%s stage=finalize duration_ms=%.2f",
        document_id,
        (perf_counter() - finalize_started) * 1000,
    )
    return {
        "document_id": document_id,
        "filename": document["original_filename"],
        "page_count": len(segments),
        "ocr_applied": ocr_applied,
        "chunks_indexed": len(chunks),
        "records_extracted": len(extracted_records),
        "validation_issues": len(validation_issues),
        "conflicts_detected": len(conflicts),
        "topics": topics,
        "status": "processed",
    }


def _process_document_job(document_id: int):
    started = perf_counter()
    conn = None
    try:
        conn = get_raw_conn()
        result = process_registered_document(conn, document_id)
        logger.info(
            "document_stage document_id=%s stage=total_ingestion duration_ms=%.2f status=%s",
            document_id,
            (perf_counter() - started) * 1000,
            result.get("status", "processed"),
        )
    except Exception as exc:
        logger.exception("Document processing failed for document_id=%s.", document_id)
        if conn is not None:
            try:
                conn.rollback()
                _set_processing_status(conn, document_id, "failed", 0, str(exc)[:1000])
            except Exception:
                logger.exception("Failed to persist processing error for document_id=%s.", document_id)
    finally:
        if conn is not None:
            conn.close()


def enqueue_document_processing(document_id: int):
    with _DOCUMENT_JOBS_LOCK:
        if document_id in _PENDING_DOCUMENT_JOBS:
            return
        _PENDING_DOCUMENT_JOBS.add(document_id)
    try:
        future = _DOCUMENT_EXECUTOR.submit(_process_document_job, document_id)
    except RuntimeError:
        with _DOCUMENT_JOBS_LOCK:
            _PENDING_DOCUMENT_JOBS.discard(document_id)
        logger.exception("Could not schedule document processing for document_id=%s.", document_id)
        return
    future.add_done_callback(lambda _future: _discard_pending_job(document_id))


def _discard_pending_job(document_id: int):
    with _DOCUMENT_JOBS_LOCK:
        _PENDING_DOCUMENT_JOBS.discard(document_id)


def resume_pending_document_processing():
    conn = get_raw_conn()
    try:
        rows = conn.execute(
            """
            SELECT id FROM documents
            WHERE status IN ('uploaded', 'processing', 'extracting', 'ocr_processing', 'generating_embeddings', 'indexing')
            ORDER BY id
            """
        ).fetchall()
        document_ids = [row["id"] for row in rows]
        if document_ids:
            conn.execute(
                """
                UPDATE documents
                SET status = 'uploaded', processing_progress = 0, processing_error = NULL
                WHERE status IN ('uploaded', 'processing', 'extracting', 'ocr_processing', 'generating_embeddings', 'indexing')
                """
            )
            conn.commit()
    finally:
        conn.close()
    for document_id in document_ids:
        enqueue_document_processing(document_id)


def retry_document_processing(conn: DatabaseSession, document_id: int) -> bool:
    row = conn.execute("SELECT status FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        return False
    if row["status"] != "failed":
        raise ValueError("Only failed documents can be retried.")
    _set_processing_status(conn, document_id, "uploaded", 0)
    return True


def ingest_document(
    conn: DatabaseSession,
    file_bytes: bytes,
    original_filename: str,
    mine_name: Optional[str] = None,
    financial_year: Optional[str] = None,
    category: str = "General",
    uploaded_by: Optional[int] = None,
) -> Dict[str, Any]:
    """Synchronous compatibility wrapper for internal callers and tests."""
    ext = Path(original_filename).suffix.lower()
    if ext not in settings.ALLOWED_EXTENSIONS:
        raise ValueError(f"File type '{ext}' is not supported. Allowed: {sorted(settings.ALLOWED_EXTENSIONS)}")
    if len(file_bytes) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise ValueError(f"File exceeds maximum size of {settings.MAX_FILE_SIZE_MB} MB.")
    safe_name = Path(original_filename.replace("\\", "/")).name
    stored_name = f"{uuid.uuid4().hex}_{safe_name}"
    file_path = settings.UPLOAD_DIR / stored_name
    file_path.write_bytes(file_bytes)
    result = register_uploaded_document(
        conn,
        stored_name,
        safe_name,
        file_path,
        len(file_bytes),
        hashlib.sha256(file_bytes).hexdigest(),
        mine_name,
        financial_year,
        category,
        uploaded_by,
    )
    if result["duplicate"]:
        file_path.unlink(missing_ok=True)
        return result
    return process_registered_document(conn, result["document_id"])


def _check_production_decline_alerts(conn: DatabaseSession, new_records: list):
    for rec in new_records:
        if rec.get("actual_production") is None or rec.get("financial_year") == "Unknown":
            continue
        cur_mt, _ = normalize_to_mt(rec["actual_production"], rec.get("unit", "MT"))
        prev_rows = conn.execute(
            """
            SELECT financial_year, actual_production, unit FROM extracted_records
            WHERE LOWER(mine_name) = LOWER(?) AND financial_year < ? AND actual_production IS NOT NULL
            ORDER BY financial_year DESC LIMIT 1
            """,
            (rec["mine_name"], rec["financial_year"]),
        ).fetchall()
        if prev_rows and cur_mt is not None:
            prev_mt, _ = normalize_to_mt(prev_rows[0]["actual_production"], prev_rows[0]["unit"])
            if prev_mt and cur_mt < prev_mt:
                pct = round(((cur_mt - prev_mt) / prev_mt) * 100, 1)
                create_notification(
                    conn,
                    alert_type="Production Alert",
                    severity="warning",
                    title=f"Production Decline: {rec['mine_name']}",
                    message=f"{rec['mine_name']} production in {rec['financial_year']} ({cur_mt} MT) declined by {abs(pct)}% compared to {prev_rows[0]['financial_year']} ({prev_mt} MT).",
                    related_entity_type="document",
                    related_entity_id=rec["document_id"],
                )


def delete_document_and_vectors(conn: DatabaseSession, document_id: int) -> bool:
    row = conn.execute("SELECT file_path FROM documents WHERE id = ?", (document_id,)).fetchone()
    if not row:
        return False
    vector_store.delete_document(document_id)
    file_path = Path(row["file_path"])
    if file_path.exists():
        file_path.unlink(missing_ok=True)
    conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
    conn.commit()
    return True
