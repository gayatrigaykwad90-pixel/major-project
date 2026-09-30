import { createContext, useCallback, useContext, useMemo, useState } from "react";
import * as authApi from "../services/authApi";
import { getToken, setToken } from "../services/api";

const AuthContext = createContext(null);
export function AuthProvider({ children }) {
  const [token, setTokenState] = useState(getToken());
  const establishSession = useCallback((result) => {
    setToken(result.access_token); setTokenState(result.access_token);
  }, []);
  const value = useMemo(() => ({
    token,
    login: async (email, password) => establishSession(await authApi.login(email, password)),
    register: async (email, password, fullName) => establishSession(await authApi.register(email, password, fullName)),
    logout: () => { setToken(null); setTokenState(null); },
  }), [token, establishSession]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
