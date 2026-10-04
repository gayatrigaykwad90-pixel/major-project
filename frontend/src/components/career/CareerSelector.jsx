/**
 * Compact target-career picker used on the Career Browser toolbar. Keeps the
 * existing profile target in sync through the onSelect handler in App.jsx.
 */
export default function CareerSelector({ careers = [], value, onChange, label = "Target career" }) {
  return (
    <label className="career-selector">
      <span className="visually-hidden">{label}</span>
      <select value={value || ""} onChange={event => onChange(event.target.value ? Number(event.target.value) : null)} aria-label={label}>
        <option value="">Select a career target</option>
        {careers.map(career => <option key={career.id} value={career.id}>{career.name}</option>)}
      </select>
    </label>
  );
}