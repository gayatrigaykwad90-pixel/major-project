import { request, json } from "./api";
export const login = (email, password) => request("/auth/login", json("POST", { email, password }));
export const register = (email, password, full_name) => request("/auth/register", json("POST", { email, password, full_name }));
export const registerTeacher = (email, password, full_name, confirm_password) => request(
  "/auth/register/teacher",
  json("POST", { email, password, full_name, confirm_password }),
);
export const verifyEmail = token => request("/auth/verify-email", json("POST", { token }));
export const resendVerification = email => request("/auth/resend-verification", json("POST", { email }));
export const getMe = () => request("/auth/me");
