export const percent = value => `${Math.round(Number(value || 0))}%`;
export const humanize = value => String(value ?? "").replaceAll("_", " ").replace(/\b\w/g, c => c.toUpperCase());
export const dateLabel = value => value ? new Date(value).toLocaleDateString() : "—";
export const clampPercent = value => Math.max(0, Math.min(100, Number(value) || 0));

/* --- presentation helpers shared by the redesigned pages ------------------
   These derive labels/tone from fields the API already returns; they never
   invent values. Gap buckets (missing/weak/moderate/strong) are the single
   source of truth for priority and colour. */

export const priorityOf = bucket => ({ missing: "Critical", weak: "High", moderate: "Medium", strong: "Met" }[bucket] || "—");

export const priorityTone = bucket => ({ missing: "critical", weak: "high", moderate: "medium", strong: "met" }[bucket] || "medium");

export const barTone = bucket => ({ missing: "low", weak: "warn", moderate: "teal", strong: "good" }[bucket] || "teal");

/* Returns true when observed proficiency (0–1) meets or exceeds the career
   target (0–1). Used so the UI never labels a skill "Met" when it is below
   target, while still respecting the backend bucket classification for priority. */
export const isMet = (proficiency, target) => {
  const obs = Math.max(0, Math.min(1, Number(proficiency || 0)));
  const t = Math.max(0, Math.min(1, Number(target || 0)));
  return t === 0 ? true : obs >= t;
};

/* Mirror of backend/app/algorithms/readiness.py so the frontend can score any
   career's gap list (used by the career browser) without extra endpoints. */
export function readinessFromGaps(gaps = []) {
  let totalWeight = 0, earned = 0;
  for (const item of gaps) {
    const target = Math.max(0, Number(item.target_proficiency || 0));
    const weight = Math.max(0, Number(item.importance ?? 1));
    const proficiency = Math.min(1, Math.max(0, Number(item.proficiency || 0)));
    totalWeight += weight;
    earned += weight * (target === 0 ? 1 : Math.min(1, proficiency / target));
  }
  return totalWeight ? Math.round((100 * earned) / totalWeight) : 0;
}

export const initials = name => {
  const parts = String(name || "").trim().split(/[\s.@]+/).filter(Boolean);
  if (!parts.length) return "EG";
  return (parts.length === 1 ? parts[0].slice(0, 2) : parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
};

export const greeting = (date = new Date()) => {
  const hour = date.getHours();
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
};

export const timeAgo = value => {
  if (!value) return "";
  const seconds = Math.round((Date.now() - new Date(value).getTime()) / 1000);
  if (Number.isNaN(seconds)) return "";
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.round(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.round(seconds / 3600)}h ago`;
  if (seconds < 604800) return `${Math.round(seconds / 86400)}d ago`;
  return dateLabel(value);
};
