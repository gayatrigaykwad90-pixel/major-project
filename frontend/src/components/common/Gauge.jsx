/**
 * Circular progress ring rendered with SVG so it scales cleanly and reads to
 * assistive tech. Tone picks the stroke colour from the shared status palette;
 * `children` is centred inside the ring.
 */
export default function Gauge({ value = 0, size = 116, stroke = 9, tone = "good", track = "var(--line)", children, label }) {
  const clamped = Math.max(0, Math.min(100, Number(value) || 0));
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference * (1 - clamped / 100);
  const colors = { good: "var(--teal)", teal: "var(--teal)", warn: "var(--clay)", low: "var(--rust)", met: "var(--sage)" };
  return (
    <div className="gauge" style={{ width: size, height: size }} role="img" aria-label={label || `${Math.round(clamped)} percent`}>
      <svg viewBox={`0 0 ${size} ${size}`} width={size} height={size} aria-hidden="true">
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke={track} strokeWidth={stroke} />
        <circle
          cx={size / 2} cy={size / 2} r={radius} fill="none"
          stroke={colors[tone] || colors.good} strokeWidth={stroke} strokeLinecap="round"
          strokeDasharray={circumference} strokeDashoffset={offset}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
          style={{ transition: "stroke-dashoffset 420ms var(--ease)" }}
        />
      </svg>
      <div className="gauge-center">{children}</div>
    </div>
  );
}
