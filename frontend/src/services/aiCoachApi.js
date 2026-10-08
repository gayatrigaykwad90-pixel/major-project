import { json, request } from "./api";

export const askAiCoach = message => request("/ai/coach", json("POST", { message }));