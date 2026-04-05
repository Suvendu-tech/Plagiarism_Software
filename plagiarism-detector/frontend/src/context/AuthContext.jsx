import { createContext, useContext, useMemo, useState, useEffect } from "react";
import { setAuthHeader } from "../api/client";

const AuthContext = createContext(null);

const TOKEN_KEY = "plagiarism_token";

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const [userId, setUserId] = useState(() =>
    localStorage.getItem("plagiarism_uid")
  );

  // Keep axios default Authorization in sync (login, refresh, logout).
  // File upload uses fetch + Bearer token; paste and other routes use api (axios).
  useEffect(() => {
    setAuthHeader(token);
  }, [token]);

  useEffect(() => {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  }, [token]);

  useEffect(() => {
    if (userId) localStorage.setItem("plagiarism_uid", userId);
    else localStorage.removeItem("plagiarism_uid");
  }, [userId]);

  const value = useMemo(
    () => ({
      token,
      userId,
      setAuth: (t, uid) => {
        // Apply immediately so axios has the header before the next paint / navigation.
        setAuthHeader(t || null);
        setToken(t);
        setUserId(uid != null ? String(uid) : null);
      },
      logout: () => {
        setAuthHeader(null);
        setToken(null);
        setUserId(null);
        localStorage.removeItem(TOKEN_KEY);
        localStorage.removeItem("plagiarism_uid");
      },
      isAuthenticated: !!token,
    }),
    [token, userId]
  );

  return (
    <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
