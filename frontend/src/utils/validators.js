export const isValidEmail = value => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(value || "").trim());
export const isValidPassword = value => String(value || "").length >= 8;
export const isAcceptedResume = file => !!file && /\.(pdf|docx)$/i.test(file.name) && file.size <= 10 * 1024 * 1024;
