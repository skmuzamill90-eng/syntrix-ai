import React, { useEffect, useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from "recharts";
import api from "../api/client";

export default function WordCloudTopics() {
  const [mine, setMine] = useState("");
  const [year, setYear] = useState("");
  const [data, setData] = useState({ word_cloud: [], topics: [], topic_trends: [] });

  const load = () => {
    const params = new URLSearchParams();
    if (mine) params.append("mine_name", mine);
    if (year) params.append("financial_year", year);
    api.get(`/analytics/wordcloud?${params.toString()}`).then((r) => setData(r.data));
  };

  useEffect(() => {
    load();
  }, []);

  const maxCount = Math.max(1, ...(data.word_cloud.map((w) => w.count) || [1]));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Word Cloud & Topic Identification</h1>
        <p className="text-sm text-slate-600">
          Analyze frequently occurring terms, major mining/geological topics, and topic trends over time.
        </p>
      </div>

      <div className="bg-white p-4 rounded-xl border flex flex-wrap gap-2">
        <input value={mine} onChange={(e) => setMine(e.target.value)} placeholder="Filter Mine (e.g. Mine A)" className="px-3 py-1.5 border rounded-lg text-sm" />
        <input value={year} onChange={(e) => setYear(e.target.value)} placeholder="Filter Year (e.g. 2024)" className="px-3 py-1.5 border rounded-lg text-sm" />
        <button onClick={load} className="px-4 py-1.5 rounded-lg bg-teal-600 text-white text-sm font-medium">
          Apply Filters
        </button>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Weighted Word Cloud */}
        <div className="bg-white p-5 rounded-xl border shadow-sm">
          <h2 className="font-semibold text-base mb-4">Term Frequency Word Cloud</h2>
          <div className="flex flex-wrap gap-2.5 items-center">
            {data.word_cloud.map((w) => {
              const size = Math.max(12, Math.round(12 + (w.count / maxCount) * 22));
              return (
                <span
                  key={w.term}
                  style={{ fontSize: `${size}px` }}
                  className="px-2 py-0.5 rounded bg-teal-50 text-teal-800 font-medium"
                  title={`${w.term}: ${w.count}`}
                >
                  {w.term}
                </span>
              );
            })}
            {data.word_cloud.length === 0 && <div className="text-sm text-slate-500">No terms extracted yet.</div>}
          </div>
        </div>

        {/* Topic Distribution */}
        <div className="bg-white p-5 rounded-xl border shadow-sm">
          <h2 className="font-semibold text-base mb-4">Topic Distribution</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.topics}>
                <XAxis dataKey="topic" tick={{ fontSize: 11 }} />
                <YAxis />
                <Tooltip />
                <Bar dataKey="score" fill="#0f766e" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
