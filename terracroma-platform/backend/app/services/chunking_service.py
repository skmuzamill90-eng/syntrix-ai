"""Text Chunking Service with configurable size, overlap, and source metadata."""
import re
import uuid
from typing import Any, Dict, List, Optional

from app.core.config import settings


_NUMERIC_CELL = re.compile(r"^[+-]?\d[\d,]*(?:\.\d+)?(?:\s*(?:%|[A-Za-z]+))?$")


def _cell_text(cell: Any) -> str:
    return "" if cell is None else str(cell).strip()


def _column_headers(header_rows: List[List[str]], column_count: int) -> List[str]:
    columns: List[List[str]] = [[] for _ in range(column_count)]
    for row in header_rows:
        inherited_group = ""
        for column in range(column_count):
            value = row[column] if column < len(row) else ""
            if value:
                inherited_group = value
            elif re.search(r"\b(?:actual|target)\b", inherited_group, re.IGNORECASE):
                value = inherited_group
            else:
                inherited_group = ""
            if value:
                columns[column].append(value)
    return [" / ".join(labels) or f"Column {index + 1}" for index, labels in enumerate(columns)]


def _table_row_texts(tables: List[Any]) -> List[tuple[str, str]]:
    """Render each table data row with its column headers and source row reference."""
    rendered: List[tuple[str, str]] = []
    for table_number, table in enumerate(tables, start=1):
        if not isinstance(table, (list, tuple)):
            continue
        rows = [
            [_cell_text(cell) for cell in row]
            for row in table
            if isinstance(row, (list, tuple)) and any(_cell_text(cell) for cell in row)
        ]
        if not rows:
            continue

        data_start = next(
            (
                index
                for index, row in enumerate(rows[1:], start=1)
                if row[0] and any(_NUMERIC_CELL.fullmatch(cell) for cell in row[1:] if cell)
            ),
            1 if len(rows) > 1 else 0,
        )
        header_rows = rows[:data_start]
        column_count = max(len(row) for row in rows)
        headers = _column_headers(header_rows, column_count)

        data_rows = rows[data_start:]
        for row_offset, row in enumerate(data_rows, start=data_start + 1):
            cells = [
                f"{headers[column]}: {value}"
                for column, value in enumerate(row)
                if value
            ]
            if cells:
                rendered.append(
                    (
                        f"Table {table_number} | " + "; ".join(cells),
                        f"Table {table_number}, row {row_offset}",
                    )
                )
    return rendered


def chunk_segments(
    document_id: int,
    segments: List[Dict[str, Any]],
    mine_name: Optional[str] = None,
    financial_year: Optional[str] = None,
    category: Optional[str] = None,
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Split extracted document segments into overlapping chunks with full provenance metadata."""
    size = chunk_size or settings.CHUNK_SIZE
    overlap = min(chunk_overlap or settings.CHUNK_OVERLAP, max(0, size // 2))

    chunks: List[Dict[str, Any]] = []
    global_idx = 0

    for seg in segments:
        page_num = seg.get("page_number", 1)
        sheet_name = seg.get("sheet_name")
        row_range = seg.get("row_range")
        source_texts = []
        text = (seg.get("raw_text") or "").strip()
        if text:
            source_texts.append((text, row_range, False))
        source_texts.extend(
            (table_text, table_row_ref, True)
            for table_text, table_row_ref in _table_row_texts(seg.get("tables") or [])
        )

        for source_text, source_ref, is_table_row in source_texts:
            start = 0
            text_len = len(source_text)
            while start < text_len:
                end = text_len if is_table_row else min(start + size, text_len)
                # Snap to sentence or whitespace boundary when not at end
                if end < text_len:
                    snap = max(
                        source_text.rfind(". ", start + size // 2, end),
                        source_text.rfind("\n", start + size // 2, end),
                    )
                    if snap > start:
                        end = snap + 1

                piece = source_text[start:end].strip()
                if piece:
                    chunks.append(
                        {
                            "chunk_uid": f"doc{document_id}_c{global_idx}_{uuid.uuid4().hex[:8]}",
                            "document_id": document_id,
                            "chunk_index": global_idx,
                            "page_number": page_num,
                            "sheet_name": sheet_name,
                            "row_ref": source_ref,
                            "mine_name": mine_name,
                            "financial_year": financial_year,
                            "category": category,
                            "content": piece,
                            "token_count": len(piece.split()),
                        }
                    )
                    global_idx += 1

                if end >= text_len:
                    break
                start = max(start + 1, end - overlap)

    return chunks
