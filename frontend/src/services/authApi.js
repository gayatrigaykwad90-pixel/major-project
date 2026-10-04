import { request, json } from "./api";
export const login = (email, password) => request("/auth/login", json("POST", { email, password }));
export const register = (email, password, full_name) => request("/auth/register", json("POST", { email, password, full_name }));
export const getMe = () => request("/auth/me");
