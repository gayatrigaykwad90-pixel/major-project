import { request } from "./api";
export const getRecommendations = () => request("/recommendations");
