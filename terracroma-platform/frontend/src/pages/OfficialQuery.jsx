import React, { useState } from "react";
import { Landmark } from "lucide-react";
import api from "../api/client";
import EvidenceCard from "../components/EvidenceCard";

export default function OfficialQuery() {
  const [question, setQuestion] = useState("");
  const [mine, setMine] = useState("");
  const [year, setYear] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    setBusy(true);
    try {
      const res = await api.post("/rag/ask", {
        question,
        mine_name: mine || null,
        financial_year: year || null,
        mode: "parliamentary",
      });
      setResult(res.data);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Official & Parliamentary Query Mode</h1>
        <p className="text-sm text-slate-600">
          Generate formal, audit-ready government & parliamentary responses backed by verifiable document citations.
        </p>
      </div>

      <form onSubmit={submit} className="bg-white p-5 rounded-xl border shadow-sm space-y-3">
        <textarea
          required
          rows={3}
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Enter Parliamentary / Ministry query (e.g., State the coal production, target achievement, and safety record of Mine A in FY 2024)..."
          className="w-full px-3 py-2 border rounded-lg text-sm"
        />
        <div className="flex flex-wrap gap-2">
          <input value={mine} onChange={(e) => setMine(e.target.value)} placeholder="Mine (Optional)" className="px-3 py-2 border rounded-lg text-sm" />
          <input value={year} onChange={(e) => setYear(e.target.value)} placeholder="Year (Optional)" className="px-3 py-2 border rounded-lg text-sm" />
          <button type="submit" disabled={busy} className="px-5 py-2 rounded-lg bg-slate-900 text-white text-sm font-medium flex items-center gap-2">
            <Landmark className="w-4 h-4" />
            {busy ? "Preparing Official Response..." : "Generate Official Response"}
          </button>
        </div>
      </form>

      {result && (
        <div className="bg-white p-6 rounded-xl border shadow-sm space-y-3">
          <div className="text-xs font-semibold uppercase text-teal-700">Official Grounded Draft</div>
          <div className="text-sm text-slate-900 whitespace-pre-wrap">{result.answer}</div>
          <EvidenceCard
            citations={result.citations}
            confidence={result.confidence}
            evidenceStrength={result.evidence_strength}
            conflicts={result.conflict_warnings}
          />
        </div>
      )}
    </div>
  );
}
