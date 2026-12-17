import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function LoginRegister() {
  const [isRegister, setIsRegister] = useState(false);
  const [email, setEmail] = useState("admin@syntrix.ai");
  const [password, setPassword] = useState("Admin@123");
  const [fullName, setFullName] = useState("");
  const [department, setDepartment] = useState("CMPDI Geology");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { login, register } = useAuth();
  const navigate = useNavigate();

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (isRegister) {
        await register({ email, password, full_name: fullName, department });
      } else {
        await login(email, password);
      }
      navigate("/");
    } catch (err) {
      setError(err.response?.data?.detail || "Authentication failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-900 p-4">
      <div className="w-full max-w-md bg-white rounded-2xl shadow-xl p-8">
        <div className="mb-6 text-center">
          <img src="/syntrix-logo.png" alt="SYNTRIX" className="w-32 h-32 rounded-2xl object-cover mx-auto mb-4" />
          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-cyan-700 mb-1">
            Intelligence Redefined
          </p>
          <h1 className="text-2xl font-bold tracking-wide text-slate-900">SYNTRIX</h1>
          <p className="text-sm text-slate-500 mt-2">
            AI-Powered Mining Intelligence
          </p>
          <p className="text-xs text-slate-400 mt-1">
            Document Intelligence · Knowledge Retrieval · Intelligent Reporting
          </p>
        </div>

        {error && <div className="mb-4 p-3 rounded-lg bg-rose-50 text-rose-700 text-sm">{error}</div>}

        <form onSubmit={submit} className="space-y-4">
          {isRegister && (
            <>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Full Name</label>
                <input
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full px-3 py-2 border rounded-lg text-sm"
                  placeholder="Dr. Rajesh Kumar"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Department</label>
                <input
                  value={department}
                  onChange={(e) => setDepartment(e.target.value)}
                  className="w-full px-3 py-2 border rounded-lg text-sm"
                />
              </div>
            </>
          )}
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Official Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3 py-2 border rounded-lg text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={busy}
            className="w-full py-2.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white font-medium text-sm disabled:opacity-50"
          >
            {busy ? "Please wait..." : isRegister ? "Create Officer Account" : "Sign In"}
          </button>
        </form>

        <div className="mt-5 text-center text-xs text-slate-500">
          {isRegister ? "Already have an account?" : "Need an officer account?"}{" "}
          <button onClick={() => setIsRegister(!isRegister)} className="text-teal-700 font-medium hover:underline">
            {isRegister ? "Sign In" : "Register"}
          </button>
        </div>
      </div>
    </div>
  );
}
