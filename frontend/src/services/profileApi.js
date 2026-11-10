import { request, json } from "./api";
export const getProfile = () => request("/profile");
export const updateProfile = (values) => request("/profile", json("PUT", values));
export const getEducation = () => request("/profile/education");
export const saveEducation = (values, id) => id
  ? request(`/profile/education/${id}`, json("PUT", values))
  : request("/profile/education", json("POST", values));
export const getProjects = () => request("/profile/projects");
export const saveProject = (values, id) => id
  ? request(`/profile/projects/${id}`, json("PUT", values))
  : request("/profile/projects", json("POST", values));
export const uploadResume = (file) => {
  const body = new FormData(); body.append("file", file);
  return request("/documents/upload", { method: "POST", body });
};
