import { request, json } from "./api";
export const getLearningPath = () => request("/learning-path");
export const getReadiness = () => request("/readiness");
export const getCurriculumGaps = () => request("/curriculum-gap");
export const getProgress = () => request("/progress");
export const startProgress = (resource_id) => request("/progress", json("POST", { resource_id }));
export const updateProgress = (id, status) => request(`/progress/${id}`, json("PUT", { status }));
export const simulateWhatIf = (improvements) => request("/what-if", json("POST", { improvements }));
export const analyzeCareerGap = (career_id) => request("/gap-analysis", json("POST", { career_id }));
