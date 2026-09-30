import { request } from "./api";
export const getCareers = () => request("/careers");
export const getCareer = (id) => request(`/careers/${id}`);
