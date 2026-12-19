"""Hybrid Retrieval Service combining FAISS Semantic Search + Keyword/BM25 Scoring + Metadata Filtering."""
import math
import re
from app.core.database import DatabaseSession
from collections import Counter
from typing import Any, Dict, List, Optional

from app.services.embedding_service import embed_query
from app.services.faiss_service import vector_store


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", (text or "").lower())


def hybrid_search(
    conn: DatabaseSession,
    query: str,
    mine_name: Optional[str] = None,
    financial_year: Optional[str] = None,
    category: Optional[str] = None,
    document_ids: Optional[List[int]] = None,
    top_k: int = 6,
    semantic_weight: float = 0.65,
) -> List[Dict[str, Any]]:
    """
    Perform metadata-filtered Hybrid Search (FAISS semantic + BM25 keyword).
    Returns ranked chunks with document filename, page/sheet/row provenance, and scores.
    """
    sql = """
        SELECT c.chunk_uid, c.document_id, c.chunk_index, c.page_number, c.sheet_name,
               c.row_ref, c.mine_name, c.financial_year, c.category, c.content,
               d.original_filename AS filename, d.file_type
        FROM chunk_metadata c
        JOIN documents d ON d.id = c.document_id
        WHERE 1=1
    """
    params: List[Any] = []
    if mine_name:
        sql += " AND LOWER(COALESCE(c.mine_name, '')) LIKE ?"
        params.append(f"%{mine_name.lower()}%")
    if financial_year:
        sql += " AND LOWER(COALESCE(c.financial_year, '')) LIKE ?"
        params.append(f"%{financial_year.lower()}%")
    if category:
        sql += " AND LOWER(COALESCE(c.category, '')) LIKE ?"
        params.append(f"%{category.lower()}%")
    if document_ids:
        placeholders = ",".join("?" for _ in document_ids)
        sql += f" AND c.document_id IN ({placeholders})"
        params.extend(document_ids)

    rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    if not rows:
        return []

    # 1. Semantic scores from FAISS
    q_vec = embed_query(query)
    faiss_hits = dict(vector_store.search(q_vec, top_k=max(50, len(rows))))

    # 2. BM25-style keyword scores
    q_tokens = _tokenize(query)
    doc_tokens_list = [_tokenize(r["content"]) for r in rows]
    avgdl = sum(len(t) for t in doc_tokens_list) / max(1, len(doc_tokens_list))
    N = len(rows)
    df = Counter()
    for toks in doc_tokens_list:
        for t in set(toks):
            df[t] += 1

    k1, b = 1.5, 0.75
    kw_scores: List[float] = []
    for toks in doc_tokens_list:
        tf = Counter(toks)
        dl = max(1, len(toks))
        score = 0.0
        for qt in q_tokens:
            if tf[qt] == 0:
                continue
            idf = math.log((N - df[qt] + 0.5) / (df[qt] + 0.5) + 1.0)
            score += idf * ((tf[qt] * (k1 + 1)) / (tf[qt] + k1 * (1 - b + b * dl / avgdl)))
        kw_scores.append(score)

    max_kw = max(kw_scores) if kw_scores and max(kw_scores) > 0 else 1.0

    # 3. Combine scores
    results: List[Dict[str, Any]] = []
    for row, kw_raw in zip(rows, kw_scores):
        sem_raw = max(0.0, faiss_hits.get(row["chunk_uid"], 0.0))
        kw_norm = kw_raw / max_kw
        combined = semantic_weight * sem_raw + (1.0 - semantic_weight) * kw_norm
        row["semantic_score"] = round(sem_raw, 4)
        row["keyword_score"] = round(kw_norm, 4)
        row["hybrid_score"] = round(combined, 4)
        results.append(row)

    results.sort(key=lambda x: x["hybrid_score"], reverse=True)
    return results[:top_k]
