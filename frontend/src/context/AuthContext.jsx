import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import * as authApi from "../services/authApi";
import { getToken, setToken, setUnauthorizedHandler } from "../services/api";

const AuthContext = createContext(null);
export function AuthProvider({ children }) {
  const [token, setTokenState] = useState(getToken());
  const establishSession = useCallback((result) => {
    setToken(result.access_token); setTokenState(result.access_token);
  }, []);
  const endSession = useCallback(() => { setToken(null); setTokenState(null); }, []);
  // Expired/invalid JWT on any authenticated call → end the session (401 auto-logout).
  useEffect(() => setUnauthorizedHandler(endSession), [endSession]);
  const value = useMemo(() => ({
    token,
    login: async (email, password) => establishSession(await authApi.login(email, password)),
    register: async (email, password, fullName) => authApi.register(email, password, fullName),
    registerTeacher: authApi.registerTeacher,
    verifyEmail: authApi.verifyEmail,
    resendVerification: authApi.resendVerification,
    logout: endSession,
  }), [token, establishSession, endSession]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
