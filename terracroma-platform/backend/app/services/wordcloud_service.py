"""Word Cloud & Topic Identification Service."""
import re
from app.core.database import DatabaseSession
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have", "has", "had",
    "not", "but", "all", "can", "will", "its", "into", "more", "than", "also", "been", "such", "their",
    "which", "when", "where", "page", "row", "columns", "sheet", "data", "report", "document", "total",
    "per", "year", "years", "using", "based", "under", "during", "between", "about", "other",
}

TOPIC_TAXONOMY = {
    "Production": ["production", "tonnes", "mt", "target", "actual", "output", "dispatch", "coal", "overburden", "stripping"],
    "Mining": ["mine", "opencast", "underground", "colliery", "bench", "seam", "excavation", "blasting", "haulage"],
    "Geology": ["geological", "seam", "strata", "borehole", "reserve", "grade", "ash", "moisture", "fault", "dip", "lithology"],
    "Safety": ["safety", "ltifr", "fatality", "injury", "accident", "dgms", "helmet", "slope", "stability", "gas", "methane"],
    "Environment": ["environment", "reclamation", "afforestation", "dust", "water", "effluent", "pollution", "clearance"],
    "Equipment": ["equipment", "shovel", "dumper", "dragline", "dozer", "crusher", "conveyor", "availability", "utilization"],
    "Infrastructure": ["railway", "siding", "chp", "washery", "power", "substation", "road", "workshop", "infrastructure"],
}


def extract_top_keywords(text: str, top_n: int = 40) -> List[Dict[str, Any]]:
    tokens = re.findall(r"[a-zA-Z]{3,}", (text or "").lower())
    filtered = [t for t in tokens if t not in STOPWORDS]
    counts = Counter(filtered)
    return [{"term": term, "count": cnt} for term, cnt in counts.most_common(top_n)]


def classify_topics(text: str) -> List[Dict[str, Any]]:
    tokens = re.findall(r"[a-zA-Z]{3,}", (text or "").lower())
    counts = Counter(tokens)
    results: List[Dict[str, Any]] = []
    for topic, kws in TOPIC_TAXONOMY.items():
        score = sum(counts[k] for k in kws)
        if score > 0:
            results.append({"topic": topic, "score": score})
    results.sort(key=lambda x: x["score"], reverse=True)
    return results


def get_wordcloud_and_topics(
    conn: DatabaseSession,
    mine_name: Optional[str] = None,
    financial_year: Optional[str] = None,
    category: Optional[str] = None,
    document_id: Optional[int] = None,
) -> Dict[str, Any]:
    sql = """
        SELECT c.content, d.financial_year, d.mine_name, d.category
        FROM chunk_metadata c
        JOIN documents d ON d.id = c.document_id
        WHERE 1=1
    """
    params: List[Any] = []
    if mine_name:
        sql += " AND LOWER(COALESCE(d.mine_name, '')) LIKE ?"
        params.append(f"%{mine_name.lower()}%")
    if financial_year:
        sql += " AND LOWER(COALESCE(d.financial_year, '')) LIKE ?"
        params.append(f"%{financial_year.lower()}%")
    if category:
        sql += " AND LOWER(COALESCE(d.category, '')) LIKE ?"
        params.append(f"%{category.lower()}%")
    if document_id:
        sql += " AND d.id = ?"
        params.append(document_id)

    rows = conn.execute(sql, params).fetchall()
    combined = "\n".join(r["content"] for r in rows)
    terms = extract_top_keywords(combined, top_n=45)
    topics = classify_topics(combined)

    # Topic trends over years
    by_year: Dict[str, List[str]] = defaultdict(list)
    for r in rows:
        fy = r["financial_year"] or "Unknown"
        by_year[fy].append(r["content"])

    topic_trends: List[Dict[str, Any]] = []
    for fy in sorted(by_year.keys()):
        yr_text = "\n".join(by_year[fy])
        yr_topics = {t["topic"]: t["score"] for t in classify_topics(yr_text)}
        entry = {"financial_year": fy}
        for t_name in TOPIC_TAXONOMY:
            entry[t_name] = yr_topics.get(t_name, 0)
        topic_trends.append(entry)

    return {
        "word_cloud": terms,
        "topics": topics,
        "topic_trends": topic_trends,
        "chunks_analyzed": len(rows),
    }
