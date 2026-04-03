import { createContext, useContext, useMemo, useState, useEffect } from "react";

const AuthContext = createContext(null);

const TOKEN_KEY = "plagiarism_token";

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY));
  const [userId, setUserId] = useState(() =>
    localStorage.getItem("plagiarism_uid")
  );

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
        setToken(t);
        setUserId(uid != null ? String(uid) : null);
      },
      logout: () => {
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
