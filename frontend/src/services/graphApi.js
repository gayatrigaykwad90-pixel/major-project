import { request } from "./api";
export const getSkillGraph = () => request("/graph/skills");