import React, { createContext, useContext, useEffect, useState } from "react";
import api from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [groqStatus, setGroqStatus] = useState({ configured: false, model: "llama-3.3-70b-versatile" });

  const refreshConfigStatus = async () => {
    try {
      const res = await api.get("/users/system/config-status");
      setGroqStatus(res.data);
    } catch {
      // ignore if unauthenticated
    }
  };

  useEffect(() => {
    const token = localStorage.getItem("syntrix_token");
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get("/auth/me")
      .then((res) => {
        setUser(res.data);
        refreshConfigStatus();
      })
      .catch(() => {
        localStorage.removeItem("syntrix_token");
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email, password) => {
    const res = await api.post("/auth/login", { email, password });
    localStorage.setItem("syntrix_token", res.data.access_token);
    setUser(res.data.user);
    await refreshConfigStatus();
    return res.data;
  };

  const register = async (payload) => {
    const res = await api.post("/auth/register", payload);
    localStorage.setItem("syntrix_token", res.data.access_token);
    setUser(res.data.user);
    await refreshConfigStatus();
    return res.data;
  };

  const logout = () => {
    localStorage.removeItem("syntrix_token");
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, groqStatus, refreshConfigStatus }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
