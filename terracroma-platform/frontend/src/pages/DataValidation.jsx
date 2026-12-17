import React, { useEffect, useState } from "react";
import { CheckCircle2 } from "lucide-react";
import api from "../api/client";

export default function DataValidation() {
  const [items, setItems] = useState([]);

  const load = () => {
    api.get("/intelligence/validations").then((r) => setItems(r.data.validations || []));
  };

  useEffect(() => {
    load();
  }, []);

  const resolve = async (id) => {
    await api.post(`/intelligence/validations/${id}/resolve`);
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Data Validation</h1>
        <p className="text-sm text-slate-600">
          Automated checks for missing values, duplicate records, inconsistent units, impossible values, and year mismatches.
        </p>
      </div>

      <div className="space-y-3">
        {items.map((v) => (
          <div key={v.id} className="bg-white p-4 rounded-xl border flex flex-wrap items-center justify-between gap-3 shadow-sm">
            <div>
              <div className="flex items-center gap-2 text-xs mb-1">
                <span className={`px-2 py-0.5 rounded-full font-semibold uppercase ${v.severity === "error" ? "bg-rose-100 text-rose-800" : "bg-amber-100 text-amber-800"}`}>
                  {v.severity}
                </span>
                <span className="font-medium text-slate-700">{v.rule_name}</span>
                <span className="text-slate-400">• {v.filename}</span>
              </div>
              <div className="text-sm text-slate-800">{v.message}</div>
            </div>
            {v.resolved ? (
              <span className="text-xs text-emerald-700 flex items-center gap-1 font-medium">
                <CheckCircle2 className="w-4 h-4" /> Resolved
              </span>
            ) : (
              <button onClick={() => resolve(v.id)} className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs hover:bg-slate-800">
                Mark Resolved
              </button>
            )}
          </div>
        ))}
        {items.length === 0 && <div className="bg-white p-8 rounded-xl border text-center text-sm text-slate-500">No validation issues found.</div>}
      </div>
    </div>
  );
}
