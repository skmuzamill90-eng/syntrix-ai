"""RAG Orchestration Service: Hybrid Retrieval + Conflict Check + Groq Grounded Generation + Evidence Chain."""
import json
from app.core.database import DatabaseSession
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.services.groq_service import GROUNDED_SYSTEM_PROMPT, generate_grounded_response, get_groq_status
from app.services.retrieval_service import hybrid_search


def _compute_evidence_strength(chunks: List[Dict[str, Any]]) -> tuple[float, str]:
    if not chunks:
        return 0.0, "Insufficient"
    top_score = chunks[0]["hybrid_score"]
    avg_top3 = sum(c["hybrid_score"] for c in chunks[:3]) / min(3, len(chunks))
    conf = round(min(0.99, max(0.05, 0.6 * top_score + 0.4 * avg_top3)), 2)
    if conf >= 0.65:
        return conf, "High"
    elif conf >= 0.35:
        return conf, "Medium"
    return conf, "Low"


def _find_relevant_conflicts(conn: DatabaseSession, chunks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    mines = {c["mine_name"] for c in chunks if c.get("mine_name")}
    if not mines:
        return []
    placeholders = ",".join("?" for _ in mines)
    rows = conn.execute(
        f"SELECT * FROM data_conflicts WHERE status = 'open' AND mine_name IN ({placeholders})",
        list(mines),
    ).fetchall()
    return [dict(r) for r in rows]


def _get_relevant_extracted_values(conn: DatabaseSession, doc_ids: List[int]) -> List[Dict[str, Any]]:
    if not doc_ids:
        return []
    placeholders = ",".join("?" for _ in doc_ids)
    rows = conn.execute(
        f"""
        SELECT r.mine_name, r.financial_year, r.target_production, r.actual_production, r.unit,
               r.stripping_ratio, r.coal_grade, r.page_number, r.sheet_name, d.original_filename AS filename
        FROM extracted_records r
        JOIN documents d ON d.id = r.document_id
        WHERE r.document_id IN ({placeholders})
        ORDER BY r.financial_year DESC
        LIMIT 10
        """,
        doc_ids,
    ).fetchall()
    return [dict(r) for r in rows]


def answer_question(
    conn: DatabaseSession,
    user_id: Optional[int],
    question: str,
    conversation_id: Optional[int] = None,
    mine_name: Optional[str] = None,
    financial_year: Optional[str] = None,
    category: Optional[str] = None,
    document_ids: Optional[List[int]] = None,
    mode: str = "assistant",
    language: str = "en",
    top_k: int = 6,
) -> Dict[str, Any]:
    now = datetime.utcnow().isoformat()

    # Ensure conversation exists
    if conversation_id is None:
        title = question[:70] + ("..." if len(question) > 70 else "")
        cur = conn.execute(
            "INSERT INTO chat_conversations (user_id, title, mode, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, title, mode, now, now),
        )
        conversation_id = cur.lastrowid
    else:
        conn.execute("UPDATE chat_conversations SET updated_at = ? WHERE id = ?", (now, conversation_id))

    # Store user message
    conn.execute(
        "INSERT INTO chat_messages (conversation_id, role, content, created_at) VALUES (?, 'user', ?, ?)",
        (conversation_id, question, now),
    )

    # Fetch recent conversation history
    hist_rows = conn.execute(
        "SELECT role, content FROM chat_messages WHERE conversation_id = ? ORDER BY id DESC LIMIT 8",
        (conversation_id,),
    ).fetchall()
    history = [dict(r) for r in reversed(hist_rows[:-1])]

    # Hybrid Retrieval
    chunks = hybrid_search(
        conn=conn,
        query=question,
        mine_name=mine_name,
        financial_year=financial_year,
        category=category,
        document_ids=document_ids,
        top_k=top_k,
    )

    confidence, strength = _compute_evidence_strength(chunks)
    doc_ids = list({c["document_id"] for c in chunks})
    conflicts = _find_relevant_conflicts(conn, chunks)
    extracted_vals = _get_relevant_extracted_values(conn, doc_ids)

    citations = [
        {
            "chunk_uid": c["chunk_uid"],
            "document_id": c["document_id"],
            "filename": c["filename"],
            "page_number": c["page_number"],
            "sheet_name": c["sheet_name"],
            "row_ref": c["row_ref"],
            "mine_name": c["mine_name"],
            "financial_year": c["financial_year"],
            "score": c["hybrid_score"],
            "excerpt": c["content"][:400],
        }
        for c in chunks
    ]

    # Insufficient evidence guard
    if not chunks or chunks[0]["hybrid_score"] < 0.08:
        answer_text = (
            "Sufficient evidence could not be found in the uploaded knowledge base to answer this question reliably. "
            "Please upload relevant mine, geological, or production documents, or broaden your metadata filters."
        )
        llm_used = False
        groq_status = get_groq_status()
    else:
        context_blocks = []
        for idx, c in enumerate(chunks, start=1):
            loc = f"Page {c['page_number']}"
            if c.get("sheet_name"):
                loc += f", Sheet '{c['sheet_name']}'"
            if c.get("row_ref"):
                loc += f", Rows {c['row_ref']}"
            context_blocks.append(
                f"[Evidence {idx}] Document ID: {c['document_id']} | File: {c['filename']} | {loc} | Mine: {c.get('mine_name') or 'N/A'} | FY: {c.get('financial_year') or 'N/A'}\n"
                f"Text: {c['content']}"
            )

        conflict_text = ""
        if conflicts:
            conflict_lines = [
                f"- CONFLICT on {cf['mine_name']} ({cf['financial_year']}) {cf['field_name']}: "
                f"{cf['doc_a_name']} (Page {cf['doc_a_page']}) reports '{cf['doc_a_value']}' vs "
                f"{cf['doc_b_name']} (Page {cf['doc_b_page']}) reports '{cf['doc_b_value']}'."
                for cf in conflicts
            ]
            conflict_text = "\n\nOPEN DATA CONFLICTS:\n" + "\n".join(conflict_lines)

        mode_instruction = ""
        if mode == "parliamentary":
            mode_instruction = (
                "\nFORMAT REQUIREMENT: Format this as an Official / Parliamentary Query Response with:\n"
                "1. Direct Factual Answer (formal government tone)\n"
                "2. Key Verified Figures Table (if applicable)\n"
                "3. Source & Evidence Verification Chain\n"
                "4. Any Data Discrepancies / Validation Notes\n"
            )

        prompt = (
            f"User Question (language={language}): {question}\n"
            f"{mode_instruction}\n"
            f"RETRIEVED CONTEXT:\n" + "\n\n".join(context_blocks) + conflict_text
        )

        llm_res = generate_grounded_response(prompt, system_prompt=GROUNDED_SYSTEM_PROMPT, history=history)
        groq_status = get_groq_status()
        if llm_res["used_llm"] and llm_res["text"]:
            answer_text = llm_res["text"]
            llm_used = True

        else:
            llm_used = False

            error_code = llm_res.get("error", "UNKNOWN_ERROR")
            reason = llm_res.get("error_message") or error_code

            answer_text = (
                "## AI Response Temporarily Unavailable\n\n"
                "Your question was processed and relevant document "
                "evidence was retrieved successfully.\n\n"
                "**AI generation failed.**\n\n"
                f"**Reason:** {reason}\n\n"
                "Please check the Groq API configuration and try again.\n\n"
                "The retrieved document citations and evidence are "
                "available separately for verification."
            )

            top_excerpts = "\n".join(
                f"• [{c['filename']}, Page {c['page_number']}]: {c['content'][:220]}..."
                for c in chunks[:3]
            )
            answer_text = (
                f"**Configuration Notice:** {reason}\n\n"
                f"**Retrieved Grounded Evidence from FAISS + Keyword Hybrid Search ({len(chunks)} chunks):**\n{top_excerpts}"
            )

    conn.execute(
        """
        INSERT INTO chat_messages (
            conversation_id, role, content, confidence, evidence_strength,
            citations_json, extracted_values_json, conflict_warnings_json, created_at
        ) VALUES (?, 'assistant', ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            conversation_id,
            answer_text,
            confidence,
            strength,
            json.dumps(citations),
            json.dumps(extracted_vals),
            json.dumps(conflicts, default=str),
            datetime.utcnow().isoformat(),
        ),
    )
    conn.commit()

    return {
        "conversation_id": conversation_id,
        "answer": answer_text,
        "confidence": confidence,
        "evidence_strength": strength,
        "llm_used": llm_used,
        "groq_configured": groq_status["configured"],
        "citations": citations,
        "extracted_values": extracted_vals,
        "conflict_warnings": conflicts,
    }


def summarize_documents(conn: DatabaseSession, document_ids: List[int], focus: str = "comprehensive") -> Dict[str, Any]:
    if not document_ids:
        return {"summary": "No documents selected.", "citations": [], "llm_used": False}

    placeholders = ",".join("?" for _ in document_ids)
    rows = conn.execute(
        f"""
        SELECT c.chunk_uid, c.document_id, c.page_number, c.sheet_name, c.content,
               d.original_filename AS filename, d.mine_name, d.financial_year
        FROM chunk_metadata c
        JOIN documents d ON d.id = c.document_id
        WHERE c.document_id IN ({placeholders})
        ORDER BY c.document_id, c.chunk_index
        LIMIT 18
        """,
        document_ids,
    ).fetchall()
    chunks = [dict(r) for r in rows]
    if not chunks:
        return {"summary": "No extracted text chunks found for the selected documents.", "citations": [], "llm_used": False}

    context = "\n\n".join(
        f"[{c['filename']}, Page {c['page_number']}] {c['content']}" for c in chunks
    )
    prompt = (
        f"Provide a structured {focus} summary (or cross-document comparison if multiple documents are provided) "
        f"strictly grounded in the following document excerpts. Cite filename and page number for every key point.\n\n{context}"
    )
    llm_res = generate_grounded_response(prompt)
    if llm_res["used_llm"] and llm_res["text"]:
        summary_text = llm_res["text"]
        llm_used = True
    else:
        llm_used = False
        bullet_lines = [f"- **{c['filename']} (Page {c['page_number']})**: {c['content'][:240]}..." for c in chunks[:5]]
        summary_text = (
            "Groq API key is not configured — showing grounded extractive key passages:\n\n" + "\n".join(bullet_lines)
        )

    return {
        "summary": summary_text,
        "llm_used": llm_used,
        "groq_configured": get_groq_status()["configured"],
        "citations": [
            {"filename": c["filename"], "page_number": c["page_number"], "document_id": c["document_id"], "excerpt": c["content"][:250]}
            for c in chunks[:8]
        ],
    }
