import React, { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer, CartesianGrid } from "recharts";
import { Sparkles } from "lucide-react";
import api from "../api/client";

export default function AnalyticsDashboard() {
  const [data, setData] = useState(null);

  useEffect(() => {
    api.get("/analytics/summary").then((r) => setData(r.data));
  }, []);

  if (!data) return <div className="text-sm text-slate-500">Loading analytics...</div>;

  const chartData = data.production_series.map((r) => ({
    label: `${r.mine_name} (${r.financial_year})`,
    Target: r.target_mt,
    Actual: r.actual_mt,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Analytics & Predictive Insights</h1>
        <p className="text-sm text-slate-600">
          Deterministic Python calculations for production trends, target vs actual, YoY growth, and statistical forecasts.
        </p>
      </div>

      {/* Target vs Actual Chart */}
      <div className="bg-white p-5 rounded-xl border shadow-sm">
        <h2 className="font-semibold text-base mb-4">Target vs Actual Production (MT)</h2>
        {chartData.length > 0 ? (
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                <YAxis />
                <Tooltip />
                <Legend />
                <Bar dataKey="Target" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Actual" fill="#0d9488" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="text-sm text-slate-500 py-10 text-center">Upload production documents to visualize trends.</div>
        )}
      </div>

      {/* Mine Comparison & YoY Growth */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white p-5 rounded-xl border shadow-sm">
          <h2 className="font-semibold text-base mb-3">Mine Comparison Summary</h2>
          <table className="w-full text-sm text-left">
            <thead className="text-xs text-slate-500 border-b">
              <tr>
                <th className="py-2">Mine</th>
                <th className="py-2">Total Actual (MT)</th>
                <th className="py-2">Total Target (MT)</th>
                <th className="py-2">Achievement</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {data.mine_comparison.map((m) => (
                <tr key={m.mine_name}>
                  <td className="py-2 font-medium">{m.mine_name}</td>
                  <td className="py-2">{m.total_actual_mt}</td>
                  <td className="py-2">{m.total_target_mt}</td>
                  <td className="py-2">{m.target_achievement_pct ? `${m.target_achievement_pct}%` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="bg-white p-5 rounded-xl border shadow-sm">
          <h2 className="font-semibold text-base mb-3">Year-over-Year Growth</h2>
          <div className="space-y-2 text-sm">
            {data.yoy_growth.map((g, i) => (
              <div key={i} className="flex items-center justify-between p-2.5 rounded bg-slate-50 border">
                <span><strong>{g.mine_name}</strong> ({g.from_year} → {g.to_year})</span>
                <span className={`font-semibold ${g.growth_pct >= 0 ? "text-emerald-700" : "text-rose-700"}`}>
                  {g.growth_pct >= 0 ? `+${g.growth_pct}%` : `${g.growth_pct}%`} ({g.delta_mt} MT)
                </span>
              </div>
            ))}
            {data.yoy_growth.length === 0 && <div className="text-slate-500 text-xs">Need 2+ years per mine for YoY growth.</div>}
          </div>
        </div>
      </div>

      {/* Predictive Insights */}
      <div className="bg-indigo-50 border border-indigo-200 rounded-xl p-5 space-y-3">
        <div className="flex items-center gap-2 font-semibold text-indigo-950">
          <Sparkles className="w-5 h-5 text-indigo-600" />
          AI Predictive Insights (Statistical Trend Projections — Not Verified Facts)
        </div>
        {data.predictive_insights.map((p) => (
          <div key={p.mine_name} className="bg-white p-3.5 rounded-lg border border-indigo-100 text-sm">
            <div className="text-[11px] font-semibold uppercase text-indigo-600 mb-1">{p.label}</div>
            <div className="text-slate-800">{p.summary}</div>
          </div>
        ))}
        {data.predictive_insights.length === 0 && (
          <div className="text-xs text-indigo-800">Upload at least 2 historical years for a mine to generate trend projections.</div>
        )}
      </div>
    </div>
  );
}
