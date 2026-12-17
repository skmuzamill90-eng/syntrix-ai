import React, { useEffect, useState } from "react";
import { Bell, Check } from "lucide-react";
import api from "../api/client";

export default function Notifications() {
  const [items, setItems] = useState([]);

  const load = () => {
    api.get("/notifications").then((r) => setItems(r.data.notifications || []));
  };

  useEffect(() => {
    load();
  }, []);

  const markRead = async (id) => {
    await api.post(`/notifications/${id}/read`);
    load();
  };

  const markAll = async () => {
    await api.post("/notifications/read-all");
    load();
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Notifications & Alert System</h1>
          <p className="text-sm text-slate-600">Production declines, data conflicts, validation issues, and generated reports.</p>
        </div>
        <button onClick={markAll} className="px-3 py-1.5 rounded-lg border bg-white text-xs font-medium hover:bg-slate-50">
          Mark All Read
        </button>
      </div>

      <div className="space-y-2.5">
        {items.map((n) => (
          <div key={n.id} className={`p-4 rounded-xl border flex items-start justify-between gap-4 ${n.is_read ? "bg-white" : "bg-teal-50 border-teal-200"}`}>
            <div className="flex items-start gap-3">
              <Bell className="w-4 h-4 text-teal-700 mt-1 shrink-0" />
              <div>
                <div className="text-xs font-semibold text-teal-800">{n.alert_type}</div>
                <div className="font-medium text-sm text-slate-900">{n.title}</div>
                <div className="text-xs text-slate-600 mt-0.5">{n.message}</div>
              </div>
            </div>
            {!n.is_read && (
              <button onClick={() => markRead(n.id)} className="text-xs text-teal-700 hover:underline flex items-center gap-1 shrink-0">
                <Check className="w-3.5 h-3.5" /> Read
              </button>
            )}
          </div>
        ))}
        {items.length === 0 && <div className="bg-white p-8 rounded-xl border text-center text-sm text-slate-500">No notifications yet.</div>}
      </div>
    </div>
  );
}
