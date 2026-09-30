export const percent = value => `${Math.round(Number(value || 0))}%`;
export const humanize = value => String(value ?? "").replaceAll("_", " ").replace(/\b\w/g, c => c.toUpperCase());
export const dateLabel = value => value ? new Date(value).toLocaleDateString() : "—";
export const clampPercent = value => Math.max(0, Math.min(100, Number(value) || 0));
