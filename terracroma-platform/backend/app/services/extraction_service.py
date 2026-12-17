"""Document Extraction Service for PDF, DOCX, XLSX, CSV, and Images."""
import re
import logging
from pathlib import Path
from time import perf_counter
from typing import Any, Callable, Dict, List, Optional, Tuple

import openpyxl
import pandas as pd
import pdfplumber
from docx import Document as DocxDocument
from pypdf import PdfReader

from app.services.ocr_service import ocr_image_file, ocr_pdf_page

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_document(
    file_path: Path,
    progress_callback: Optional[Callable[[str, int, int], None]] = None,
) -> Tuple[List[Dict[str, Any]], bool]:
    """
    Extract structured page/sheet segments from PDF, DOCX, XLSX, CSV, or Image.
    Returns (segments, ocr_applied).
    Each segment has: page_number, sheet_name, row_range, extraction_method, raw_text, tables.
    """
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        return _extract_pdf(file_path, progress_callback)
    elif ext == ".docx":
        segments = _extract_docx(file_path)
        if progress_callback:
            progress_callback("extracting", 1, 1)
        return segments, False
    elif ext in {".xlsx", ".xls"}:
        segments = _extract_excel(file_path)
        if progress_callback:
            progress_callback("extracting", 1, 1)
        return segments, False
    elif ext == ".csv":
        segments = _extract_csv(file_path)
        if progress_callback:
            progress_callback("extracting", 1, 1)
        return segments, False
    elif ext in {".png", ".jpg", ".jpeg", ".tiff", ".bmp"}:
        started = perf_counter()
        if progress_callback:
            progress_callback("ocr_processing", 1, 1)
        txt, _ = ocr_image_file(file_path)
        return [
            {
                "page_number": 1,
                "sheet_name": None,
                "row_range": None,
                "extraction_method": "tesseract_ocr",
                "raw_text": clean_text(txt),
                "tables": [],
                "_ocr_duration_ms": (perf_counter() - started) * 1000,
            }
        ], True
    else:
        raise ValueError(f"Unsupported file extension: {ext}")


def _extract_pdf(
    file_path: Path,
    progress_callback: Optional[Callable[[str, int, int], None]] = None,
) -> Tuple[List[Dict[str, Any]], bool]:
    segments: List[Dict[str, Any]] = []
    ocr_applied = False

    if HAS_PYMUPDF:
        doc = fitz.open(str(file_path))
        total_pages = len(doc)
        pdf = None
        try:
            try:
                pdf = pdfplumber.open(str(file_path))
            except Exception as exc:
                logger.warning("Could not open PDF for table extraction (%s).", type(exc).__name__)

            for idx in range(total_pages):
                page_num = idx + 1
                text = clean_text(doc[idx].get_text("text") or "")
                tables: List[List[List[str]]] = []
                if pdf is not None and idx < len(pdf.pages):
                    try:
                        raw_tables = pdf.pages[idx].extract_tables() or []
                        tables = [[[str(c or "").strip() for c in row] for row in tbl] for tbl in raw_tables]
                    except Exception as exc:
                        logger.warning(
                            "PDF table extraction failed for page %s (%s).",
                            page_num,
                            type(exc).__name__,
                        )
                method = "pymupdf"
                ocr_duration_ms = 0.0
                if len(text) < 40:
                    if progress_callback:
                        progress_callback("ocr_processing", page_num, total_pages)
                    ocr_started = perf_counter()
                    ocr_txt = clean_text(ocr_pdf_page(file_path, page_num))
                    ocr_duration_ms = (perf_counter() - ocr_started) * 1000
                    if len(ocr_txt) > len(text):
                        text = ocr_txt
                        method = "tesseract_ocr"
                        ocr_applied = True
                elif progress_callback:
                    progress_callback("extracting", page_num, total_pages)
                segments.append(
                    {
                        "page_number": page_num,
                        "sheet_name": None,
                        "row_range": None,
                        "extraction_method": method,
                        "raw_text": text,
                        "tables": tables,
                        "_ocr_duration_ms": ocr_duration_ms,
                    }
                )
        finally:
            if pdf is not None:
                pdf.close()
            doc.close()
        return segments, ocr_applied

    # Fallback: pdfplumber + pypdf + Tesseract OCR
    try:
        with pdfplumber.open(str(file_path)) as pdf:
            total_pages = len(pdf.pages)
            for idx, page in enumerate(pdf.pages):
                page_num = idx + 1
                text = clean_text(page.extract_text() or "")
                raw_tables = page.extract_tables() or []
                tables = [[[str(c or "").strip() for c in row] for row in tbl] for tbl in raw_tables]
                method = "pdfplumber"
                ocr_duration_ms = 0.0
                if len(text) < 40:
                    if progress_callback:
                        progress_callback("ocr_processing", page_num, total_pages)
                    ocr_started = perf_counter()
                    ocr_txt = clean_text(ocr_pdf_page(file_path, page_num))
                    ocr_duration_ms = (perf_counter() - ocr_started) * 1000
                    if len(ocr_txt) > len(text):
                        text = ocr_txt
                        method = "tesseract_ocr"
                        ocr_applied = True
                elif progress_callback:
                    progress_callback("extracting", page_num, total_pages)
                segments.append(
                    {
                        "page_number": page_num,
                        "sheet_name": None,
                        "row_range": None,
                        "extraction_method": method,
                        "raw_text": text,
                        "tables": tables,
                        "_ocr_duration_ms": ocr_duration_ms,
                    }
                )
        return segments, ocr_applied
    except Exception:
        reader = PdfReader(str(file_path))
        total_pages = len(reader.pages)
        for idx, page in enumerate(reader.pages):
            page_num = idx + 1
            text = clean_text(page.extract_text() or "")
            method = "pypdf"
            ocr_duration_ms = 0.0
            if len(text) < 40:
                if progress_callback:
                    progress_callback("ocr_processing", page_num, total_pages)
                ocr_started = perf_counter()
                ocr_txt = clean_text(ocr_pdf_page(file_path, page_num))
                ocr_duration_ms = (perf_counter() - ocr_started) * 1000
                if len(ocr_txt) > len(text):
                    text = ocr_txt
                    method = "tesseract_ocr"
                    ocr_applied = True
            elif progress_callback:
                progress_callback("extracting", page_num, total_pages)
            segments.append(
                {
                    "page_number": page_num,
                    "sheet_name": None,
                    "row_range": None,
                    "extraction_method": method,
                    "raw_text": text,
                    "tables": [],
                    "_ocr_duration_ms": ocr_duration_ms,
                }
            )
        return segments, ocr_applied


def _extract_docx(file_path: Path) -> List[Dict[str, Any]]:
    doc = DocxDocument(str(file_path))
    lines: List[str] = []
    for p in doc.paragraphs:
        if p.text.strip():
            lines.append(p.text.strip())

    tables: List[List[List[str]]] = []
    for tbl in doc.tables:
        tbl_rows = []
        for row in tbl.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            tbl_rows.append(cells)
            lines.append(" | ".join(cells))
        tables.append(tbl_rows)

    full_text = clean_text("\n".join(lines))
    # Split into logical ~2500-char page sections for page-level citations
    if not full_text:
        return [{"page_number": 1, "sheet_name": None, "row_range": None, "extraction_method": "python-docx", "raw_text": "", "tables": tables}]

    segments: List[Dict[str, Any]] = []
    chunk_chars = 2500
    for i in range(0, len(full_text), chunk_chars):
        page_num = (i // chunk_chars) + 1
        segments.append(
            {
                "page_number": page_num,
                "sheet_name": None,
                "row_range": None,
                "extraction_method": "python-docx",
                "raw_text": full_text[i : i + chunk_chars],
                "tables": tables if page_num == 1 else [],
            }
        )
    return segments


def _extract_excel(file_path: Path) -> List[Dict[str, Any]]:
    wb = openpyxl.load_workbook(str(file_path), data_only=True)
    segments: List[Dict[str, Any]] = []
    for idx, sheet_name in enumerate(wb.sheetnames):
        ws = wb[sheet_name]
        rows_data: List[List[str]] = []
        text_lines: List[str] = []
        for row_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
            vals = [str(v).strip() if v is not None else "" for v in row]
            if any(vals):
                rows_data.append(vals)
                text_lines.append(f"Row {row_idx}: " + " | ".join(vals))
        segments.append(
            {
                "page_number": idx + 1,
                "sheet_name": sheet_name,
                "row_range": f"1-{ws.max_row}",
                "extraction_method": "openpyxl",
                "raw_text": clean_text("\n".join(text_lines)),
                "tables": [rows_data] if rows_data else [],
            }
        )
    wb.close()
    return segments


def _extract_csv(file_path: Path) -> List[Dict[str, Any]]:
    df = pd.read_csv(str(file_path)).fillna("")
    headers = [str(c) for c in df.columns]
    rows_data = [headers] + [[str(v) for v in row] for row in df.values.tolist()]
    lines = ["Columns: " + " | ".join(headers)]
    for i, row in enumerate(df.values.tolist(), start=1):
        lines.append(f"Row {i}: " + " | ".join(str(v) for v in row))
    return [
        {
            "page_number": 1,
            "sheet_name": "CSV",
            "row_range": f"1-{len(df)}",
            "extraction_method": "pandas_csv",
            "raw_text": clean_text("\n".join(lines)),
            "tables": [rows_data],
        }
    ]
