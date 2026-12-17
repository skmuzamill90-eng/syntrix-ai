import React, { useEffect, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  Activity, AlertTriangle, Bell, Bot, CheckCircle2, Cloud, Database,
  FileBarChart, FileSearch, FileText, FolderOpen, Landmark, LayoutDashboard,
  LogOut, ShieldAlert, Upload, Users, Sparkles,
} from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/assistant", label: "AI Assistant", icon: Bot },
  { to: "/knowledge-base", label: "RAG Knowledge Base", icon: Database },
  { to: "/reports", label: "AI Report Generator", icon: FileBarChart },
  { to: "/official-query", label: "Parliamentary Query", icon: Landmark },
  { to: "/upload", label: "Document Upload", icon: Upload },
  { to: "/documents", label: "Document Management", icon: FolderOpen },
  { to: "/summarize", label: "Summarization", icon: FileText },
  { to: "/extraction", label: "Data Extraction", icon: FileSearch },
  { to: "/validation", label: "Data Validation", icon: CheckCircle2 },
  { to: "/conflicts", label: "Conflict Detection", icon: AlertTriangle },
  { to: "/analytics", label: "Analytics & Insights", icon: Activity },
  { to: "/wordcloud", label: "Word Cloud & Topics", icon: Cloud },
  { to: "/notifications", label: "Notifications", icon: Bell },
  { to: "/users", label: "Users & AI Config", icon: Users },
];

export default function Layout({ children }) {
  const { user, logout, groqStatus } = useAuth();
  const navigate = useNavigate();
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    api
      .get("/notifications?unread_only=true")
      .then((res) => setUnreadCount(res.data.unread_count || 0))
      .catch(() => {});
  }, []);

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Sidebar */}
      <aside className="w-64 bg-slate-900 text-slate-200 flex flex-col shrink-0">
        <div className="px-5 py-4 border-b border-slate-800 flex items-center gap-2.5">
          <img src="/syntrix-logo.png" alt="SYNTRIX" className="w-10 h-10 rounded-lg object-cover shrink-0" />
          <div>
            <div className="font-semibold text-white leading-tight tracking-wide">SYNTRIX</div>
            <div className="text-[10px] text-cyan-400 tracking-[0.08em]">INTELLIGENCE REDEFINED</div>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-0.5">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `flex items-center justify-between px-3 py-2 rounded-lg text-sm transition ${
                  isActive
                    ? "bg-teal-600 text-white font-medium"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`
              }
            >
              <span className="flex items-center gap-2.5">
                <Icon className="w-4 h-4 shrink-0" />
                {label}
              </span>
              {to === "/notifications" && unreadCount > 0 && (
                <span className="px-1.5 py-0.5 text-[10px] rounded-full bg-rose-500 text-white font-semibold">
                  {unreadCount}
                </span>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t border-slate-800 text-xs">
          <div className="text-slate-400 truncate">{user?.full_name}</div>
          <div className="text-slate-500 truncate mb-2">
            {user?.email} • <span className="uppercase text-teal-400">{user?.role_name}</span>
          </div>
          <button
            onClick={() => {
              logout();
              navigate("/login");
            }}
            className="w-full flex items-center justify-center gap-1.5 py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200"
          >
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {!groqStatus?.configured && (
          <div className="bg-amber-50 border-b border-amber-200 px-6 py-2.5 flex items-center justify-between text-sm text-amber-900">
            <span className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-amber-600 shrink-0" />
              <span>
                <strong>Groq API Key Not Configured:</strong> Retrieval (FAISS + Hybrid Search) is active, and you can configure{" "}
                <code>GROQ_API_KEY</code> to enable live Groq synthesis.
              </span>
            </span>
            <Link to="/users" className="px-3 py-1 rounded bg-amber-600 text-white text-xs font-medium hover:bg-amber-700 shrink-0">
              Configure Groq API
            </Link>
          </div>
        )}
        {groqStatus?.configured && (
          <div className="bg-teal-50 border-b border-teal-200 px-6 py-1.5 flex items-center justify-between text-xs text-teal-900">
            <span className="flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-teal-600" />
              Groq Generative AI Active ({groqStatus.model}) • FAISS Hybrid RAG Grounding Enabled
            </span>
          </div>
        )}

        <main className="flex-1 p-6 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}
