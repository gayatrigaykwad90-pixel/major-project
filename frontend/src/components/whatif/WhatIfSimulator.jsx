import { useState } from "react";

/**
 * Hypothetical improvement form. It selects from the student's current gap list
 * so the simulated skill ids are always real; the parent owns the network call
 * and passes the result back through onSimulate.
 */
export default function WhatIfSimulator({ gaps = [], busy = false, onSimulate }) {
  const [skillId, setSkillId] = useState("");
  const [proficiency, setProficiency] = useState(0.8);

  function submit(event) {
    event.preventDefault();
    if (!skillId) return;
    onSimulate(Number(skillId), Number(proficiency));
  }

  if (!gaps.length) {
    return <p className="empty">Choose a career target and add evidence to run a simulation.</p>;
  }

  return (
    <form className="whatif-form" onSubmit={submit}>
      <p className="muted">This simulation doesn’t change your saved evidence or profile.</p>
      <div className="form-grid">
        <label>
          Skill
          <select value={skillId} onChange={event => setSkillId(event.target.value)} required>
            <option value="">Choose a skill</option>
            {gaps.map(gap => <option key={gap.skill_id} value={gap.skill_id}>{gap.skill_name} — now {Math.round((gap.proficiency || 0) * 100)}%</option>)}
          </select>
        </label>
        <label>
          Hypothetical proficiency ({Math.round(proficiency * 100)}%)
          <input type="range" min="0" max="1" step="0.05" value={proficiency} onChange={event => setProficiency(event.target.value)} />
        </label>
      </div>
      <button type="submit" className="primary" disabled={busy || !skillId}>{busy ? "Simulating…" : "Simulate"}</button>
    </form>
  );
}