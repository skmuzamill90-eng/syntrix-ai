import React, { useEffect, useState } from "react";
import { Search, Database } from "lucide-react";
import api from "../api/client";

export default function RagKnowledgeBase() {
  const [query, setQuery] = useState("");
  const [mine, setMine] = useState("");
  const [year, setYear] = useState("");
  const [weight, setWeight] = useState(0.65);
  const [results, setResults] = useState([]);
  const [stats, setStats] = useState({ total_documents: 0, total_chunks: 0, faiss_vectors: 0 });

  useEffect(() => {
    api.get("/rag/stats").then((r) => setStats(r.data)).catch(() => {});
  }, []);

  const search = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    const res = await api.post("/rag/search", {
      query,
      mine_name: mine || null,
      financial_year: year || null,
      semantic_weight: Number(weight),
      top_k: 12,
    });
    setResults(res.data.results || []);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">RAG Knowledge Base & FAISS Inspector</h1>
          <p className="text-sm text-slate-600">Hybrid Retrieval: Sentence-Transformer Semantic Search + BM25 Keyword Search</p>
        </div>
        <div className="flex items-center gap-3 text-xs bg-white px-4 py-2 rounded-xl border">
          <Database className="w-4 h-4 text-teal-600" />
          <span>Docs: <strong>{stats.total_documents}</strong></span>
          <span>Chunks: <strong>{stats.total_chunks}</strong></span>
          <span>FAISS Vectors: <strong>{stats.faiss_vectors}</strong></span>
        </div>
      </div>

      <form onSubmit={search} className="bg-white p-4 rounded-xl border space-y-3 shadow-sm">
        <div className="flex flex-wrap gap-2">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search indexed chunks (e.g., seam thickness, stripping ratio, Mine A)..."
            className="flex-1 min-w-[240px] px-3 py-2 border rounded-lg text-sm"
          />
          <input value={mine} onChange={(e) => setMine(e.target.value)} placeholder="Mine" className="w-36 px-3 py-2 border rounded-lg text-sm" />
          <input value={year} onChange={(e) => setYear(e.target.value)} placeholder="Year" className="w-28 px-3 py-2 border rounded-lg text-sm" />
          <button type="submit" className="px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-medium flex items-center gap-1.5">
            <Search className="w-4 h-4" /> Hybrid Search
          </button>
        </div>
        <div className="flex items-center gap-3 text-xs text-slate-600">
          <span>Semantic Weight: <strong>{Math.round(weight * 100)}%</strong> (Keyword: {Math.round((1 - weight) * 100)}%)</span>
          <input type="range" min="0" max="1" step="0.05" value={weight} onChange={(e) => setWeight(e.target.value)} className="w-48" />
        </div>
      </form>

      <div className="space-y-3">
        {results.map((r) => (
          <div key={r.chunk_uid} className="bg-white p-4 rounded-xl border shadow-sm text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2 text-xs">
              <span className="font-semibold text-teal-800">
                {r.filename} • Page {r.page_number} {r.sheet_name ? `• Sheet ${r.sheet_name}` : ""}
              </span>
              <span className="text-slate-500">
                Hybrid: <strong>{r.hybrid_score}</strong> (Semantic: {r.semantic_score} | Keyword: {r.keyword_score})
              </span>
            </div>
            <p className="text-slate-700 whitespace-pre-wrap">{r.content}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
