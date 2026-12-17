import React from "react";
import { FileText, ShieldCheck, AlertTriangle } from "lucide-react";

export default function EvidenceCard({ citations = [], confidence, evidenceStrength, conflicts = [] }) {
  const badgeColor =
    evidenceStrength === "High"
      ? "bg-emerald-100 text-emerald-800"
      : evidenceStrength === "Medium"
      ? "bg-amber-100 text-amber-800"
      : "bg-rose-100 text-rose-800";

  return (
    <div className="mt-3 space-y-2.5">
      {evidenceStrength && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-medium ${badgeColor}`}>
            <ShieldCheck className="w-3.5 h-3.5" />
            Evidence Strength: {evidenceStrength} ({Math.round((confidence || 0) * 100)}%)
          </span>
          <span className="text-slate-500">
            Traceable Chain: Fact → Document ID → Page/Sheet → Original Text
          </span>
        </div>
      )}

      {conflicts.length > 0 && (
        <div className="p-3 rounded-lg bg-rose-50 border border-rose-200 text-xs text-rose-900 space-y-1">
          <div className="font-semibold flex items-center gap-1.5">
            <AlertTriangle className="w-4 h-4 text-rose-600" />
            Data Conflict Detected (Manual Verification Required)
          </div>
          {conflicts.map((cf) => (
            <div key={cf.id}>
              • <strong>{cf.mine_name} ({cf.financial_year})</strong>: {cf.doc_a_name} (p.{cf.doc_a_page}) ={" "}
              <strong>{cf.doc_a_value}</strong> vs {cf.doc_b_name} (p.{cf.doc_b_page}) = <strong>{cf.doc_b_value}</strong>
            </div>
          ))}
        </div>
      )}

      {citations.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {citations.slice(0, 4).map((c, idx) => (
            <div key={c.chunk_uid || idx} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs">
              <div className="flex items-center justify-between font-medium text-slate-800 mb-1">
                <span className="flex items-center gap-1 truncate">
                  <FileText className="w-3.5 h-3.5 text-teal-600 shrink-0" />
                  <span className="truncate">{c.filename}</span>
                </span>
                <span className="text-teal-700 shrink-0 ml-2">
                  Page {c.page_number}
                  {c.sheet_name ? ` • ${c.sheet_name}` : ""}
                </span>
              </div>
              <p className="text-slate-600 line-clamp-3">{c.excerpt}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
