import { request } from "./api";

export async function getCareers() {
  const pageSize = 100;
  const careers = [];
  for (let offset = 0; ; offset += pageSize) {
    const page = await request(`/careers?limit=${pageSize}&offset=${offset}`);
    careers.push(...page);
    if (page.length < pageSize) return careers;
  }
}

export const getCareer = (id) => request(`/careers/${id}`);
