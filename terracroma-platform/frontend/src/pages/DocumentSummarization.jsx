import React, { useEffect, useState } from "react";
import { FileText } from "lucide-react";
import api from "../api/client";
import EvidenceCard from "../components/EvidenceCard";

export default function DocumentSummarization() {
  const [docs, setDocs] = useState([]);
  const [selectedIds, setSelectedIds] = useState([]);
  const [focus, setFocus] = useState("comprehensive");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/documents").then((r) => setDocs(r.data.documents || []));
  }, []);

  const toggle = (id) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const runSummarize = async () => {
    if (selectedIds.length === 0) return;
    setBusy(true);
    try {
      const res = await api.post("/rag/summarize", { document_ids: selectedIds, focus });
      setResult(res.data);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Document Summarization & Cross-Doc Comparison</h1>
        <p className="text-sm text-slate-600">Select one document to summarize, or multiple documents to compare.</p>
      </div>

      <div className="bg-white p-5 rounded-xl border space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2">
          {docs.map((d) => (
            <label key={d.id} className="flex items-center gap-2 p-2.5 border rounded-lg text-xs cursor-pointer hover:bg-slate-50">
              <input type="checkbox" checked={selectedIds.includes(d.id)} onChange={() => toggle(d.id)} />
              <span className="truncate font-medium">{d.original_filename}</span>
            </label>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select value={focus} onChange={(e) => setFocus(e.target.value)} className="px-3 py-2 border rounded-lg text-sm">
            <option value="comprehensive">Comprehensive Summary</option>
            <option value="geological">Geological Summary</option>
            <option value="production">Production Summary</option>
            <option value="safety">Safety Summary</option>
            <option value="comparison">Cross-Document Comparison</option>
          </select>
          <button
            onClick={runSummarize}
            disabled={busy || selectedIds.length === 0}
            className="px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-medium flex items-center gap-2 disabled:opacity-50"
          >
            <FileText className="w-4 h-4" /> {busy ? "Summarizing..." : "Generate Grounded Summary"}
          </button>
        </div>
      </div>

      {result && (
        <div className="bg-white p-6 rounded-xl border space-y-3">
          <h2 className="font-semibold text-lg">Grounded Summary</h2>
          <div className="text-sm text-slate-800 whitespace-pre-wrap">{result.summary}</div>
          <EvidenceCard citations={result.citations} />
        </div>
      )}
    </div>
  );
}
