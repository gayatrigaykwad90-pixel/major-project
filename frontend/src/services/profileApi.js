import { request, json } from "./api";
export const getProfile = () => request("/profile");
export const updateProfile = (values) => request("/profile", json("PUT", values));
export const uploadResume = (file) => {
  const body = new FormData(); body.append("file", file);
  return request("/documents/upload", { method: "POST", body });
};
