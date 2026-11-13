import { request, json } from "./api";

export const getPendingTeachers = () => request("/admin/teachers/pending");
export const getApprovedTeachers = () => request("/admin/teachers/approved");
export const approveTeacher = id => request(`/admin/teachers/${id}/approve`, json("POST", {}));
export const rejectTeacher = id => request(`/admin/teachers/${id}/reject`, json("POST", {}));
export const suspendTeacher = id => request(`/admin/teachers/${id}/suspend`, json("POST", {}));
