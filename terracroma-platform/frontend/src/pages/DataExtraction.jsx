import React, { useEffect, useState } from "react";
import api from "../api/client";

export default function DataExtraction() {
  const [records, setRecords] = useState([]);

  useEffect(() => {
    api.get("/intelligence/records").then((r) => setRecords(r.data.records || []));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Structured Data Extraction</h1>
        <p className="text-sm text-slate-600">
          Extracted mining, production, geological, and safety fields stored in MySQL with source traceability.
        </p>
      </div>

      <div className="bg-white rounded-xl border overflow-x-auto shadow-sm">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Mine</th>
              <th className="px-4 py-3">FY</th>
              <th className="px-4 py-3">Target</th>
              <th className="px-4 py-3">Actual</th>
              <th className="px-4 py-3">Unit</th>
              <th className="px-4 py-3">Coal Grade</th>
              <th className="px-4 py-3">Stripping Ratio</th>
              <th className="px-4 py-3">Source</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {records.map((r) => (
              <tr key={r.id} className="hover:bg-slate-50">
                <td className="px-4 py-3 font-medium">{r.mine_name}</td>
                <td className="px-4 py-3">{r.financial_year}</td>
                <td className="px-4 py-3">{r.target_production ?? "—"}</td>
                <td className="px-4 py-3 font-semibold text-teal-700">{r.actual_production ?? "—"}</td>
                <td className="px-4 py-3">{r.unit}</td>
                <td className="px-4 py-3">{r.coal_grade || "—"}</td>
                <td className="px-4 py-3">{r.stripping_ratio ?? "—"}</td>
                <td className="px-4 py-3 text-xs text-slate-500">{r.filename} (p.{r.page_number})</td>
                <td className="px-4 py-3">
                  <span className={`px-2 py-0.5 rounded-full text-xs ${r.validation_status === "valid" ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`}>
                    {r.validation_status}
                  </span>
                </td>
              </tr>
            ))}
            {records.length === 0 && (
              <tr>
                <td colSpan={9} className="px-4 py-8 text-center text-slate-500">No structured records extracted yet.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
