import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import AsyncStorage from "@react-native-async-storage/async-storage";

const AuthContext = createContext(null);
const TOKEN_KEY = "veritext_token";
const UID_KEY = "veritext_uid";

export function AuthProvider({ children }) {
  const [token, setToken] = useState(null);
  const [userId, setUserId] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    (async () => {
      try {
        const [t, u] = await Promise.all([
          AsyncStorage.getItem(TOKEN_KEY),
          AsyncStorage.getItem(UID_KEY),
        ]);
        setToken(t);
        setUserId(u);
      } finally {
        setReady(true);
      }
    })();
  }, []);

  const value = useMemo(
    () => ({
      token,
      userId,
      ready,
      async login(accessToken, uid) {
        setToken(accessToken);
        setUserId(uid != null ? String(uid) : null);
        await AsyncStorage.setItem(TOKEN_KEY, accessToken);
        if (uid != null) await AsyncStorage.setItem(UID_KEY, String(uid));
      },
      async logout() {
        setToken(null);
        setUserId(null);
        await AsyncStorage.multiRemove([TOKEN_KEY, UID_KEY]);
      },
    }),
    [token, userId, ready]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be inside AuthProvider");
  return ctx;
}
