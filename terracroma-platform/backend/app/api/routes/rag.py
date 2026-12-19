import json
from app.core.database import DatabaseSession

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_current_user
from app.core.database import get_db
from app.schemas.api_schemas import KnowledgeSearchRequest, RagQueryRequest, SummarizeRequest
from app.services.faiss_service import vector_store
from app.services.rag_service import answer_question, summarize_documents
from app.services.retrieval_service import hybrid_search

router = APIRouter(prefix="/rag", tags=["RAG & AI Assistant"])


@router.post("/ask")
def ask_rag(req: RagQueryRequest, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    return answer_question(
        conn=conn,
        user_id=user["id"],
        question=req.question,
        conversation_id=req.conversation_id,
        mine_name=req.mine_name,
        financial_year=req.financial_year,
        category=req.category,
        document_ids=req.document_ids,
        mode=req.mode,
        language=req.language,
        top_k=req.top_k,
    )


@router.post("/search")
def search_knowledge_base(req: KnowledgeSearchRequest, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    results = hybrid_search(
        conn=conn,
        query=req.query,
        mine_name=req.mine_name,
        financial_year=req.financial_year,
        category=req.category,
        top_k=req.top_k,
        semantic_weight=req.semantic_weight,
    )
    return {
        "results": results,
        "faiss_total_vectors": len(vector_store.metadata),
    }


@router.get("/stats")
def knowledge_base_stats(user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    total_docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    total_chunks = conn.execute("SELECT COUNT(*) FROM chunk_metadata").fetchone()[0]
    return {
        "total_documents": total_docs,
        "total_chunks": total_chunks,
        "faiss_vectors": len(vector_store.metadata),
    }


@router.post("/summarize")
def summarize(req: SummarizeRequest, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    ids = req.document_ids or ([req.document_id] if req.document_id else [])
    return summarize_documents(conn, ids, focus=req.focus)


@router.get("/conversations")
def list_conversations(user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    rows = conn.execute(
        "SELECT * FROM chat_conversations WHERE user_id = ? ORDER BY updated_at DESC LIMIT 30",
        (user["id"],),
    ).fetchall()
    return {"conversations": [dict(r) for r in rows]}


@router.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(conversation_id: int, user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    conv = conn.execute("SELECT * FROM chat_conversations WHERE id = ?", (conversation_id,)).fetchone()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = []
    for r in conn.execute("SELECT * FROM chat_messages WHERE conversation_id = ? ORDER BY id ASC", (conversation_id,)).fetchall():
        m = dict(r)
        m["citations"] = json.loads(m.pop("citations_json") or "[]")
        m["extracted_values"] = json.loads(m.pop("extracted_values_json") or "[]")
        m["conflict_warnings"] = json.loads(m.pop("conflict_warnings_json") or "[]")
        msgs.append(m)
    return {"conversation": dict(conv), "messages": msgs}
