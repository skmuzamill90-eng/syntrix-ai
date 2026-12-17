import React, { useEffect, useState } from "react";
import { Download, FileBarChart } from "lucide-react";
import api, { apiBase } from "../api/client";

const REPORT_TYPES = [
  "Annual Production Report",
  "Mine Performance Report",
  "Geological Summary",
  "Production Trend Report",
  "Safety Report",
  "Historical Comparison",
  "Parliamentary Query Report",
  "Custom Report",
];

export default function ReportGenerator() {
  const [reportType, setReportType] = useState("Annual Production Report");
  const [documents, setDocuments] = useState([]);
  const [sourceDocumentId, setSourceDocumentId] = useState("");
  const [mineName, setMineName] = useState("");
  const [year, setYear] = useState("");
  const [dateRange, setDateRange] = useState("");
  const [custom, setCustom] = useState("");
  const [reports, setReports] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const [reportResponse, documentResponse] = await Promise.all([
        api.get("/reports"),
        api.get("/documents"),
      ]);
      setReports(reportResponse.data.reports || []);
      setDocuments(documentResponse.data.documents || []);
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to load reports and uploaded documents.");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const generate = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await api.post("/reports/generate", {
        report_type: reportType,
        source_document_id: Number(sourceDocumentId),
        mine_name: mineName || null,
        financial_year: year || null,
        date_range: dateRange || null,
        custom_instructions: custom || null,
      });
      load();
    } catch (err) {
      setError(err.response?.data?.detail || "Report generation failed.");
    } finally {
      setBusy(false);
    }
  };

  const downloadFile = async (id, format, title) => {
    const res = await api.get(`/reports/${id}/download?format=${format}`, { responseType: "blob" });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", `${title.replace(/\s+/g, "_")}.${format}`);
    document.body.appendChild(link);
    link.click();
    link.remove();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">AI Automated Report Generator</h1>
        <p className="text-sm text-slate-600">
          Select an uploaded source document. Reports use its extracted production figures and cite source pages in PDF + DOCX.
        </p>
      </div>

      <form onSubmit={generate} className="bg-white p-5 rounded-xl border shadow-sm space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Source Document (Required)</label>
          <select
            required
            value={sourceDocumentId}
            onChange={(e) => setSourceDocumentId(e.target.value)}
            className="w-full px-3 py-2 border rounded-lg text-sm"
          >
            <option value="">Select an uploaded document</option>
            {documents.filter((document) => document.status === "processed").map((document) => (
              <option key={document.id} value={document.id}>
                {document.original_filename} · {document.page_count} pages · {document.status}
              </option>
            ))}
          </select>
          {!documents.some((document) => document.status === "processed") && (
            <p className="mt-1 text-xs text-amber-700">Upload and process a document before generating a report.</p>
          )}
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Report Type</label>
            <select value={reportType} onChange={(e) => setReportType(e.target.value)} className="w-full px-3 py-2 border rounded-lg text-sm">
              {REPORT_TYPES.map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Mine (Optional)</label>
            <input value={mineName} onChange={(e) => setMineName(e.target.value)} placeholder="Mine A" className="w-full px-3 py-2 border rounded-lg text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Financial Year</label>
            <input value={year} onChange={(e) => setYear(e.target.value)} placeholder="2024" className="w-full px-3 py-2 border rounded-lg text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Date Range</label>
            <input value={dateRange} onChange={(e) => setDateRange(e.target.value)} placeholder="2020-2025" className="w-full px-3 py-2 border rounded-lg text-sm" />
          </div>
        </div>

        <textarea
          value={custom}
          onChange={(e) => setCustom(e.target.value)}
          placeholder="Optional custom focus or specific parameters to highlight..."
          rows={2}
          className="w-full px-3 py-2 border rounded-lg text-sm"
        />

        {error && <div className="p-3 rounded bg-rose-50 text-rose-700 text-sm">{error}</div>}

        <button
          type="submit"
          disabled={busy || !sourceDocumentId}
          className="px-5 py-2.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-medium flex items-center gap-2 disabled:opacity-50"
        >
          <FileBarChart className="w-4 h-4" />
          {busy ? "Generating RAG Report (PDF & DOCX)..." : "Generate Report"}
        </button>
      </form>

      <div className="space-y-3">
        {reports.map((r) => (
          <div key={r.id} className="bg-white p-5 rounded-xl border shadow-sm space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="font-semibold text-slate-900">{r.title}</h3>
                <div className="text-xs text-slate-500">{r.report_type} • {r.created_at}</div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => downloadFile(r.id, "pdf", r.title)}
                  className="px-3 py-1.5 rounded-lg bg-rose-600 text-white text-xs font-medium flex items-center gap-1 hover:bg-rose-700"
                >
                  <Download className="w-3.5 h-3.5" /> PDF
                </button>
                <button
                  onClick={() => downloadFile(r.id, "docx", r.title)}
                  className="px-3 py-1.5 rounded-lg bg-indigo-600 text-white text-xs font-medium flex items-center gap-1 hover:bg-indigo-700"
                >
                  <Download className="w-3.5 h-3.5" /> DOCX
                </button>
              </div>
            </div>
            <p className="text-sm text-slate-700 whitespace-pre-wrap line-clamp-4">{r.summary_text}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
