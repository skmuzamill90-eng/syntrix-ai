import React, { useEffect, useState } from "react";
import { KeyRound, Shield } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function UserManagement() {
  const { user, groqStatus, refreshConfigStatus } = useAuth();
  const [users, setUsers] = useState([]);
  const [apiKey, setApiKey] = useState("");
  const [model, setModel] = useState(groqStatus?.model || "llama-3.3-70b-versatile");
  const [msg, setMsg] = useState("");
  const [msgType, setMsgType] = useState("");
  const canConfigure = ["admin", "superadmin"].includes(user?.role_name);

  const loadUsers = () => {
    if (user?.role_name === "admin") {
      api.get("/users").then((r) => setUsers(r.data.users || [])).catch(() => {});
    }
  };

  useEffect(() => {
    loadUsers();
  }, [user]);

  const saveGroq = async (e) => {
    e.preventDefault();
    setMsg("");
    setMsgType("");
    try {
      await api.post("/users/system/groq-config", { groq_api_key: apiKey, groq_model: model });
      setApiKey("");
      await refreshConfigStatus();
      setMsg("Groq API configuration updated successfully.");
      setMsgType("success");
    } catch (err) {
      setMsg(err.response?.data?.detail || "Failed to update Groq configuration (Admin role required).");
      setMsgType("error");
    }
  };

  const changeRole = async (id, roleName, isActive) => {
    await api.patch(`/users/${id}`, { role_name: roleName, is_active: isActive });
    loadUsers();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">User Management & Groq AI Configuration</h1>
        <p className="text-sm text-slate-600">Manage role-based access control (RBAC) and Groq API credentials.</p>
      </div>

      {!canConfigure && (
        <div className="max-w-2xl rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          Only an administrator can configure the Groq API key. Sign in with an admin account or ask your administrator
          to configure it.
        </div>
      )}

      {/* Groq API Config */}
      {canConfigure && <form onSubmit={saveGroq} className="bg-white p-5 rounded-xl border shadow-sm space-y-4 max-w-2xl">
        <div className="flex items-center gap-2 font-semibold text-slate-900">
          <KeyRound className="w-5 h-5 text-teal-600" />
          Groq Generative AI Configuration
        </div>
        <div className="text-xs text-slate-600">
          Status:{" "}
          <strong className={groqStatus?.configured ? "text-emerald-700" : "text-amber-700"}>
            {groqStatus?.configured ? `Configured (${groqStatus.model})` : "Not Configured"}
          </strong>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <input
            type="password"
            required
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="Enter GROQ_API_KEY"
            className="px-3 py-2 border rounded-lg text-sm"
          />
          <input
            value={model}
            onChange={(e) => setModel(e.target.value)}
            placeholder="llama-3.3-70b-versatile"
            className="px-3 py-2 border rounded-lg text-sm"
          />
        </div>
        {msg && (
          <div className={`text-xs font-medium ${msgType === "error" ? "text-rose-700" : "text-emerald-700"}`}>
            {msg}
          </div>
        )}
        <button type="submit" className="px-4 py-2 rounded-lg bg-teal-600 text-white text-sm font-medium">
          Save Groq Configuration
        </button>
      </form>}

      {/* RBAC Users Table */}
      {user?.role_name === "admin" && (
        <div className="bg-white rounded-xl border overflow-x-auto shadow-sm">
          <div className="px-4 py-3 border-b font-semibold text-sm flex items-center gap-2">
            <Shield className="w-4 h-4 text-teal-600" /> Registered Users
          </div>
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3 font-medium">{u.full_name}</td>
                  <td className="px-4 py-3">{u.email}</td>
                  <td className="px-4 py-3">{u.department}</td>
                  <td className="px-4 py-3">
                    <select
                      value={u.role_name}
                      onChange={(e) => changeRole(u.id, e.target.value, Boolean(u.is_active))}
                      className="px-2 py-1 border rounded text-xs"
                    >
                      <option value="admin">admin</option>
                      <option value="officer">officer</option>
                      <option value="geologist">geologist</option>
                      <option value="viewer">viewer</option>
                    </select>
                  </td>
                  <td className="px-4 py-3 text-xs">{u.is_active ? "Active" : "Disabled"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
