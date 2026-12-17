import React, { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import api from "../api/client";

export default function ConflictDetection() {
  const [conflicts, setConflicts] = useState([]);
  const [inputs, setInputs] = useState({});

  const load = () => {
    api.get("/intelligence/conflicts").then((r) => setConflicts(r.data.conflicts || []));
  };

  useEffect(() => {
    load();
  }, []);

  const resolve = async (id) => {
    const val = inputs[id]?.value;
    if (!val) return;
    await api.post(`/intelligence/conflicts/${id}/resolve`, {
      verified_value: val,
      resolution_notes: inputs[id]?.notes || "Manually verified by officer",
    });
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Cross-Document Conflict Detection</h1>
        <p className="text-sm text-slate-600">
          SYNTRIX never silently chooses between conflicting figures. Review both sources and verify manually.
        </p>
      </div>

      <div className="space-y-4">
        {conflicts.map((cf) => (
          <div key={cf.id} className="bg-white p-5 rounded-xl border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <AlertTriangle className="w-5 h-5 text-rose-600" />
                {cf.mine_name} — FY {cf.financial_year} ({cf.field_name})
              </div>
              <span className={`px-2.5 py-0.5 rounded-full text-xs font-medium ${cf.status === "open" ? "bg-rose-100 text-rose-800" : "bg-emerald-100 text-emerald-800"}`}>
                {cf.status.toUpperCase()}
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
              <div className="p-3 rounded-lg bg-slate-50 border">
                <div className="text-xs text-slate-500">Source Document A (Page {cf.doc_a_page})</div>
                <div className="font-medium text-slate-800">{cf.doc_a_name}</div>
                <div className="text-lg font-bold text-teal-700 mt-1">{cf.doc_a_value}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 border">
                <div className="text-xs text-slate-500">Source Document B (Page {cf.doc_b_page})</div>
                <div className="font-medium text-slate-800">{cf.doc_b_name}</div>
                <div className="text-lg font-bold text-rose-700 mt-1">{cf.doc_b_value}</div>
              </div>
            </div>

            {cf.status === "open" ? (
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <input
                  placeholder="Enter verified value (e.g. 12.5 MT)"
                  value={inputs[cf.id]?.value || ""}
                  onChange={(e) => setInputs({ ...inputs, [cf.id]: { ...inputs[cf.id], value: e.target.value } })}
                  className="px-3 py-1.5 border rounded-lg text-sm"
                />
                <input
                  placeholder="Verification notes"
                  value={inputs[cf.id]?.notes || ""}
                  onChange={(e) => setInputs({ ...inputs, [cf.id]: { ...inputs[cf.id], notes: e.target.value } })}
                  className="flex-1 min-w-[200px] px-3 py-1.5 border rounded-lg text-sm"
                />
                <button onClick={() => resolve(cf.id)} className="px-4 py-1.5 rounded-lg bg-teal-600 text-white text-sm font-medium">
                  Verify & Resolve
                </button>
              </div>
            ) : (
              <div className="text-xs text-emerald-800 flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4" />
                Verified Value: <strong>{cf.verified_value}</strong> ({cf.resolution_notes})
              </div>
            )}
          </div>
        ))}
        {conflicts.length === 0 && <div className="bg-white p-8 rounded-xl border text-center text-sm text-slate-500">No data conflicts detected.</div>}
      </div>
    </div>
  );
}
