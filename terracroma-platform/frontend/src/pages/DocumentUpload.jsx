import React, { useEffect, useRef, useState } from "react";
import { Upload, CheckCircle2 } from "lucide-react";
import api from "../api/client";

const STATUS_LABELS = {
  uploaded: "Uploaded",
  processing: "Extracting",
  extracting: "Extracting",
  ocr_processing: "OCR Processing",
  generating_embeddings: "Generating Embeddings",
  indexing: "Indexing",
  processed: "Ready",
  failed: "Failed",
};

function formatFileSize(bytes) {
  if (!Number.isFinite(bytes)) return "—";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function DocumentUpload() {
  const [file, setFile] = useState(null);
  const [mineName, setMineName] = useState("Mine A");
  const [financialYear, setFinancialYear] = useState("2024");
  const [category, setCategory] = useState("Production");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [uploadProgress, setUploadProgress] = useState(0);
  const uploadStartedAt = useRef(null);
  const visibilityMeasurePending = useRef(false);

  useEffect(() => {
    if (!result?.document_id || !visibilityMeasurePending.current) return undefined;
    const frame = requestAnimationFrame(() => {
      visibilityMeasurePending.current = false;
      setResult((previous) => ({
        ...previous,
        uploadToVisibleMs: Math.round(performance.now() - uploadStartedAt.current),
      }));
    });
    return () => cancelAnimationFrame(frame);
  }, [result?.document_id]);

  useEffect(() => {
    if (!result?.document_id || ["processed", "failed"].includes(result.status)) return undefined;
    let active = true;
    let timer;
    const pollStatus = async () => {
      try {
        const response = await api.get(`/documents/${result.document_id}/status`);
        if (!active) return;
        const document = response.data.document;
        setResult((previous) => ({
          ...previous,
          ...document,
          aiReadyMs: document.status === "processed" && uploadStartedAt.current
            ? Math.round(performance.now() - uploadStartedAt.current)
            : previous?.aiReadyMs,
        }));
        if (["processed", "failed"].includes(document.status)) clearInterval(timer);
      } catch {
        if (active) setError("Processing status is temporarily unavailable; the upload remains saved.");
      }
    };
    pollStatus();
    timer = setInterval(pollStatus, 1500);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [result?.document_id, result?.status]);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError("");
    setResult(null);
    setUploadProgress(0);
    uploadStartedAt.current = performance.now();
    const formData = new FormData();
    formData.append("file", file);
    if (mineName) formData.append("mine_name", mineName);
    if (financialYear) formData.append("financial_year", financialYear);
    formData.append("category", category);

    try {
      const res = await api.post("/documents/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: (progressEvent) => {
          if (progressEvent.total) {
            setUploadProgress(Math.round((progressEvent.loaded / progressEvent.total) * 100));
          }
        },
      });
      visibilityMeasurePending.current = true;
      setResult(res.data);
    } catch (err) {
      if (err.response?.data?.detail) {
        setError(err.response.data.detail);
      } else if (err.code === "ERR_NETWORK") {
        setError("Upload failed: the backend is unreachable at http://localhost:8000.");
      } else {
        setError(`Upload failed (${err.response?.status || "unknown error"}).`);
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Document Upload & Ingestion Pipeline</h1>
        <p className="text-sm text-slate-600">
          Supports PDF (native & scanned), DOCX, XLSX, CSV, and Images (PNG/JPG/TIFF via Tesseract OCR).
        </p>
      </div>

      <form onSubmit={handleUpload} className="bg-white p-6 rounded-xl border border-slate-200 space-y-4 shadow-sm">
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">Select Document</label>
          <input
            type="file"
            required
            accept=".pdf,.docx,.xlsx,.xls,.csv,.png,.jpg,.jpeg,.tiff,.bmp"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="w-full text-sm border rounded-lg p-2"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Mine Name</label>
            <input value={mineName} onChange={(e) => setMineName(e.target.value)} className="w-full px-3 py-2 border rounded-lg text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Financial Year</label>
            <input value={financialYear} onChange={(e) => setFinancialYear(e.target.value)} className="w-full px-3 py-2 border rounded-lg text-sm" />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Category</label>
            <select value={category} onChange={(e) => setCategory(e.target.value)} className="w-full px-3 py-2 border rounded-lg text-sm">
              <option>Production</option>
              <option>Geology</option>
              <option>Safety</option>
              <option>Environment</option>
              <option>Equipment</option>
              <option>Infrastructure</option>
              <option>General</option>
            </select>
          </div>
        </div>

        {error && <div className="p-3 rounded bg-rose-50 text-rose-700 text-sm">{error}</div>}

        <button
          type="submit"
          disabled={busy || !file}
          className="px-5 py-2.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-medium flex items-center gap-2 disabled:opacity-50"
        >
          <Upload className="w-4 h-4" />
          {busy ? "Uploading document..." : "Upload document"}
        </button>
        <p className="text-xs text-slate-500">
          Extraction, OCR, embeddings, and indexing continue in the background after upload.
        </p>
        {busy && (
          <div className="space-y-1" role="status" aria-live="polite">
            <div className="flex justify-between text-xs text-slate-600">
              <span>Uploading file</span><span>{uploadProgress}%</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-100">
              <div className="h-full bg-teal-600 transition-all" style={{ width: `${uploadProgress}%` }} />
            </div>
          </div>
        )}
      </form>

      {result && (
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-5 space-y-2 text-sm text-emerald-950">
          <div className="font-semibold flex items-center gap-2">
            {result.status === "processed"
              ? <CheckCircle2 className="w-5 h-5 text-emerald-600" />
              : <span className="w-3 h-3 rounded-full bg-teal-600 animate-pulse" />}
            {result.duplicate ? "Existing document found" : "Document uploaded"}
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 pt-2 text-xs">
            <div><strong>File:</strong> {result.original_filename || result.filename}</div>
            <div><strong>Size:</strong> {formatFileSize(result.file_size_bytes)}</div>
            <div><strong>Uploaded:</strong> {result.created_at ? new Date(result.created_at).toLocaleString() : "Just now"}</div>
            {result.page_count > 0 && <div><strong>Pages/Sheets:</strong> {result.page_count}</div>}
            {result.status === "processed" && <div><strong>OCR Applied:</strong> {result.ocr_applied ? "Yes (Tesseract)" : "No"}</div>}
            {result.uploadToVisibleMs != null && (
              <div><strong>Upload to visible:</strong> {(result.uploadToVisibleMs / 1000).toFixed(2)} s</div>
            )}
            {result.aiReadyMs && <div><strong>Upload to AI-ready:</strong> {(result.aiReadyMs / 1000).toFixed(2)} s</div>}
          </div>
          <div className="pt-2">
            <div className="flex justify-between text-xs">
              <strong>Status: {STATUS_LABELS[result.status] || result.status}</strong>
              <span>{result.processing_progress || 0}%</span>
            </div>
            <div className="mt-1 h-2 overflow-hidden rounded-full bg-white/80">
              <div
                className={`h-full transition-all ${result.status === "failed" ? "bg-rose-600" : "bg-teal-600"}`}
                style={{ width: `${result.processing_progress || 0}%` }}
              />
            </div>
            {result.processing_error && <div className="mt-2 text-xs text-rose-700">{result.processing_error}</div>}
            {result.status === "failed" && (
              <button
                type="button"
                onClick={async () => {
                  try {
                    const response = await api.post(`/documents/${result.document_id}/retry`);
                    setResult((current) => ({ ...current, ...response.data, processing_error: null }));
                  } catch (retryError) {
                    setError(retryError.response?.data?.detail || "Document processing retry failed.");
                  }
                }}
                className="mt-2 text-xs font-medium text-teal-800 underline"
              >
                Retry processing
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
