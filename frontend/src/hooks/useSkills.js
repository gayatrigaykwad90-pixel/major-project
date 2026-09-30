import { useCallback, useEffect, useState } from "react";
import { getSkills } from "../services/skillApi";
export function useSkills(enabled = true) {
  const [skills, setSkills] = useState([]), [loading, setLoading] = useState(enabled), [error, setError] = useState("");
  const refresh = useCallback(async () => {
    if (!enabled) return;
    setLoading(true); setError("");
    try { setSkills(await getSkills()); } catch (e) { setError(e.message); }
    finally { setLoading(false); }
  }, [enabled]);
  useEffect(() => { refresh(); }, [refresh]);
  return { skills, loading, error, refresh };
}
