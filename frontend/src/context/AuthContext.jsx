import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiClient } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadSession = useCallback(async () => {
    try {
      const res = await apiClient.get("/bff/auth/session/");
      setUser(res.data.user);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  const login = async (credentials) => {
    const res = await apiClient.post("/bff/auth/login/", credentials);
    setUser(res.data.user);
    return res.data.user;
  };

  const registerCitizen = async (payload) => {
    const res = await apiClient.post("/bff/auth/register/", payload);
    setUser(res.data.user);
    return res.data;
  };

  const logout = async () => {
    try {
      await apiClient.post("/bff/auth/logout/");
    } catch {
      // Clear client session state even if network fails
    } finally {
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider value={{ user, setUser, loading, login, registerCitizen, logout, refreshUser: loadSession }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
