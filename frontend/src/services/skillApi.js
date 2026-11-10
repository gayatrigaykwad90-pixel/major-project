import { request, json } from "./api";
export const getSkills = () => request("/skills");
export const getSkillCatalog = () => request("/skills/catalog");
export const claimSkills = (skill_ids) => request("/skills/claims", json("POST", { skill_ids }));
export const extractSkills = (payload) => request("/skills/extract", json("POST", payload));
export const commitSkills = (document_id, candidates) => request("/skills/commit", json("POST", { document_id, candidates }));
export const getSkill = (id) => request(`/skills/${id}`);
