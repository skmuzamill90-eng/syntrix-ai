import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bot, Database, FileBarChart, Upload, AlertTriangle, CheckCircle2, FileText } from "lucide-react";
import api from "../api/client";

export default function Dashboard() {
  const [summary, setSummary] = useState(null);

  useEffect(() => {
    api.get("/analytics/summary").then((r) => setSummary(r.data)).catch(() => {});
  }, []);

  const kpis = summary?.kpis || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">SYNTRIX Command Center</h1>
        <p className="text-sm text-slate-600">
          Generative AI + FAISS RAG + OCR + Evidence-Based Mining & Geological Reporting
        </p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        {[
          { label: "Uploaded Documents", val: kpis.total_documents ?? 0, icon: FileText, color: "text-teal-700" },
          { label: "FAISS Vector Chunks", val: kpis.total_chunks ?? 0, icon: Database, color: "text-indigo-700" },
          { label: "Total Production (MT)", val: kpis.total_production_mt ?? 0, icon: CheckCircle2, color: "text-emerald-700" },
          { label: "Open Data Conflicts", val: kpis.open_conflicts ?? 0, icon: AlertTriangle, color: "text-rose-700" },
          { label: "Generated Reports", val: kpis.generated_reports ?? 0, icon: FileBarChart, color: "text-amber-700" },
        ].map((card) => (
          <div key={card.label} className="bg-white p-4 rounded-xl border border-slate-200 shadow-sm">
            <div className="flex items-center justify-between text-xs text-slate-500 mb-1">
              <span>{card.label}</span>
              <card.icon className={`w-4 h-4 ${card.color}`} />
            </div>
            <div className="text-2xl font-bold text-slate-900">{card.val}</div>
          </div>
        ))}
      </div>

      {/* Core 3 Pillars */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <Link to="/assistant" className="p-6 bg-white rounded-xl border border-slate-200 hover:border-teal-500 transition shadow-sm">
          <Bot className="w-8 h-8 text-teal-600 mb-3" />
          <h2 className="font-semibold text-lg text-slate-900">1. Intelligent AI Assistant</h2>
          <p className="text-sm text-slate-600 mt-1">
            Ask natural-language & voice questions grounded in uploaded mining documents with page-level citations and conflict alerts.
          </p>
        </Link>
        <Link to="/knowledge-base" className="p-6 bg-white rounded-xl border border-slate-200 hover:border-teal-500 transition shadow-sm">
          <Database className="w-8 h-8 text-indigo-600 mb-3" />
          <h2 className="font-semibold text-lg text-slate-900">2. RAG Knowledge Base</h2>
          <p className="text-sm text-slate-600 mt-1">
            Hybrid FAISS semantic + BM25 keyword search across chunked PDFs, Word docs, Excel sheets, CSVs, and OCR scans.
          </p>
        </Link>
        <Link to="/reports" className="p-6 bg-white rounded-xl border border-slate-200 hover:border-teal-500 transition shadow-sm">
          <FileBarChart className="w-8 h-8 text-amber-600 mb-3" />
          <h2 className="font-semibold text-lg text-slate-900">3. AI Report Generator</h2>
          <p className="text-sm text-slate-600 mt-1">
            Automatically generate Annual Production, Geological, Safety, and Parliamentary reports in PDF & DOCX with charts.
          </p>
        </Link>
      </div>

      {/* Quick Upload CTA */}
      <div className="bg-teal-900 text-white rounded-xl p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h3 className="font-semibold text-lg">Ingest New Geological or Mining Documents</h3>
          <p className="text-sm text-teal-100">
            Pipeline: Upload → Text & Table Extraction → Tesseract OCR → Structured Validation → Conflict Check → Sentence-Transformer + FAISS
          </p>
        </div>
        <Link to="/upload" className="px-4 py-2.5 rounded-lg bg-white text-teal-900 font-medium text-sm flex items-center gap-2 shrink-0 hover:bg-teal-50">
          <Upload className="w-4 h-4" /> Upload Document
        </Link>
      </div>
    </div>
  );
}
