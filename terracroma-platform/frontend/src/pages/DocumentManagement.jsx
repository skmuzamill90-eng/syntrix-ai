import React, { useCallback, useEffect, useRef, useState } from "react";
import { Trash2, Eye, RefreshCw } from "lucide-react";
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
  return bytes < 1024 * 1024
    ? `${(bytes / 1024).toFixed(1)} KB`
    : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function DocumentManagement() {
  const [docs, setDocs] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loadingPages, setLoadingPages] = useState(false);
  const [error, setError] = useState("");
  const [previewLoadedMs, setPreviewLoadedMs] = useState(null);
  const previewStartedAt = useRef(null);

  const load = useCallback(async () => {
    try {
      const response = await api.get("/documents");
      setDocs(response.data.documents || []);
      setError("");
    } catch {
      setError("Could not load the document list.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const hasPendingDocuments = docs.some((doc) => !["processed", "failed"].includes(doc.status));
  useEffect(() => {
    if (!hasPendingDocuments) return undefined;
    let timer;
    const poll = async () => {
      await load();
      timer = setTimeout(poll, 2000);
    };
    timer = setTimeout(poll, 2000);
    return () => clearTimeout(timer);
  }, [hasPendingDocuments, load]);

  useEffect(() => {
    if (!selected || previewStartedAt.current == null) return undefined;
    const frame = requestAnimationFrame(() => {
      setPreviewLoadedMs(Math.round(performance.now() - previewStartedAt.current));
      previewStartedAt.current = null;
    });
    return () => cancelAnimationFrame(frame);
  }, [selected?.document.id, selected?.pages.length]);

  const handleDelete = async (id) => {
    if (!confirm("Delete document and remove its vectors from FAISS?")) return;
    await api.delete(`/documents/${id}`);
    setSelected(null);
    load();
  };

  const inspectDoc = async (id) => {
    setLoadingPages(true);
    setError("");
    setPreviewLoadedMs(null);
    previewStartedAt.current = performance.now();
    try {
      const [statusResponse, pagesResponse] = await Promise.all([
        api.get(`/documents/${id}/status`),
        api.get(`/documents/${id}/pages?offset=0&limit=10`),
      ]);
      const document = docs.find((doc) => doc.id === id) || statusResponse.data.document;
      setSelected({
        document: { ...document, ...statusResponse.data.document },
        pages: pagesResponse.data.pages,
        nextOffset: pagesResponse.data.next_offset,
        hasMore: pagesResponse.data.has_more,
      });
    } catch {
      setError("Could not load the document preview.");
    } finally {
      setLoadingPages(false);
    }
  };

  const loadMorePages = async () => {
    if (!selected || loadingPages || !selected.hasMore) return;
    setLoadingPages(true);
    try {
      const response = await api.get(
        `/documents/${selected.document.id}/pages?offset=${selected.nextOffset}&limit=10`
      );
      setSelected((current) => ({
        ...current,
        pages: [...current.pages, ...response.data.pages],
        nextOffset: response.data.next_offset,
        hasMore: response.data.has_more,
      }));
    } catch {
      setError("Could not load more document pages.");
    } finally {
      setLoadingPages(false);
    }
  };

  const retryDocument = async (id) => {
    try {
      await api.post(`/documents/${id}/retry`);
      await load();
    } catch (retryError) {
      setError(retryError.response?.data?.detail || "Could not retry document processing.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Document Management</h1>
        <p className="text-sm text-slate-600">Manage uploaded mining/geological files, OCR status, and FAISS chunk counts.</p>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        {error && <div className="m-4 rounded bg-rose-50 p-3 text-sm text-rose-700">{error}</div>}
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Filename</th>
              <th className="px-4 py-3">Mine</th>
              <th className="px-4 py-3">Year</th>
              <th className="px-4 py-3">Category</th>
              <th className="px-4 py-3">File Size</th>
              <th className="px-4 py-3">Uploaded</th>
              <th className="px-4 py-3">Processing</th>
              <th className="px-4 py-3">OCR</th>
              <th className="px-4 py-3">Chunks</th>
              <th className="px-4 py-3">Records</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {docs.map((d) => (
              <tr key={d.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-medium text-slate-900">{d.original_filename}</td>
                <td className="px-4 py-3">{d.mine_name || "—"}</td>
                <td className="px-4 py-3">{d.financial_year || "—"}</td>
                <td className="px-4 py-3">{d.category}</td>
                <td className="px-4 py-3 whitespace-nowrap">{formatFileSize(d.file_size_bytes)}</td>
                <td className="px-4 py-3 whitespace-nowrap">{d.created_at ? new Date(d.created_at).toLocaleString() : "—"}</td>
                <td className="px-4 py-3 min-w-48">
                  <div className="flex justify-between gap-2 text-xs">
                    <span>{STATUS_LABELS[d.status] || d.status}</span>
                    <span>{d.processing_progress || 0}%</span>
                  </div>
                  <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full ${d.status === "failed" ? "bg-rose-600" : "bg-teal-600"}`}
                      style={{ width: `${d.processing_progress || 0}%` }}
                    />
                  </div>
                  {d.status === "failed" && (
                    <button onClick={() => retryDocument(d.id)} className="mt-1 inline-flex items-center gap-1 text-xs text-teal-700">
                      <RefreshCw className="h-3 w-3" /> Retry
                    </button>
                  )}
                </td>
                <td className="px-4 py-3">
                  {d.status === "processed" ? (d.ocr_applied ? "Tesseract" : "Native") : "—"}
                </td>
                <td className="px-4 py-3">{d.chunk_count}</td>
                <td className="px-4 py-3">{d.record_count}</td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button onClick={() => inspectDoc(d.id)} className="text-teal-700 hover:underline inline-flex items-center gap-1 text-xs">
                    <Eye className="w-3.5 h-3.5" /> View
                  </button>
                  <button onClick={() => handleDelete(d.id)} className="text-rose-600 hover:underline inline-flex items-center gap-1 text-xs">
                    <Trash2 className="w-3.5 h-3.5" /> Delete
                  </button>
                </td>
              </tr>
            ))}
            {docs.length === 0 && (
              <tr>
                <td colSpan={11} className="px-4 py-8 text-center text-slate-500">No documents uploaded yet.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {selected && (
        <div className="bg-white p-5 rounded-xl border border-slate-200 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-lg">
              {selected.document.original_filename} — {STATUS_LABELS[selected.document.status] || selected.document.status}
            </h2>
            <button onClick={() => setSelected(null)} className="text-xs text-slate-500 hover:underline">Close</button>
          </div>
          {previewLoadedMs != null && (
            <div className="text-xs text-slate-500">First preview render: {(previewLoadedMs / 1000).toFixed(2)} s</div>
          )}
          {selected.document.processing_error && (
            <div className="rounded bg-rose-50 p-3 text-sm text-rose-700">{selected.document.processing_error}</div>
          )}
          <div className="space-y-3 max-h-96 overflow-y-auto">
            {selected.pages.map((p, idx) => (
              <div key={idx} className="p-3 rounded-lg bg-slate-50 border text-xs">
                <div className="font-semibold text-teal-800 mb-1">
                  Page {p.page_number} {p.sheet_name ? `(${p.sheet_name})` : ""} • Method: {p.extraction_method}
                </div>
                <pre className="whitespace-pre-wrap font-sans text-slate-700">{p.raw_text}</pre>
              </div>
            ))}
          </div>
          {selected.hasMore && (
            <button
              onClick={loadMorePages}
              disabled={loadingPages}
              className="rounded border px-3 py-2 text-xs font-medium text-slate-700 disabled:opacity-50"
            >
              {loadingPages ? "Loading pages..." : "Load 10 more pages"}
            </button>
          )}
          {loadingPages && selected.pages.length === 0 && <div className="text-sm text-slate-500">Loading preview...</div>}
        </div>
      )}
    </div>
  );
}
