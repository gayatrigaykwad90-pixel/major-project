import { useMemo } from "react";

/**
 * Skill dependency map. Nodes are laid out in category columns (foundational →
 * core → advanced) and connected by prerequisite edges from /graph/skills.
 * Proficiency is joined in from /skills so each node can show the student's
 * current level; nodes whose prerequisites are unmet render as locked.
 *
 * The same structure is exposed to assistive technology as a text list, so the
 * SVG is aria-hidden.
 */
const COL_W = 190;
const ROW_H = 96;
const NODE_R = 30;
const CATEGORY_ORDER = ["foundational", "core", "advanced"];
const LOCK_THRESHOLD = 50;

function categoryOf(node) {
  return String(node.category || "core").toLowerCase();
}

export default function SkillGraph({ nodes = [], edges = [], proficiencyById = {}, loading }) {
  const layout = useMemo(() => {
    const skills = nodes.filter(node => node.group === "skill");
    const categories = [...new Set(skills.map(categoryOf))].sort((a, b) => {
      const ai = CATEGORY_ORDER.indexOf(a);
      const bi = CATEGORY_ORDER.indexOf(b);
      return (ai === -1 ? 99 : ai) - (bi === -1 ? 99 : bi);
    });

    const columns = categories.map(category => skills.filter(node => categoryOf(node) === category));
    const rowCount = Math.max(1, ...columns.map(column => column.length));
    const width = Math.max(760, categories.length * COL_W + 120);
    const height = rowCount * ROW_H + 96;

    const positions = {};
    columns.forEach((column, columnIndex) => {
      column.forEach((node, rowIndex) => {
        positions[node.id] = { x: 80 + columnIndex * COL_W, y: 70 + rowIndex * ROW_H, node };
      });
    });

    const prerequisites = {};
    edges.filter(edge => edge.type === "PREREQUISITE_FOR").forEach(edge => {
      (prerequisites[edge.target] ||= []).push(edge.source);
    });

    const skillIdOf = nodeId => Number(String(nodeId).split(":")[1]);
    const levelOf = nodeId => {
      const value = proficiencyById[skillIdOf(nodeId)];
      return typeof value === "number" ? value : null;
    };
    const locked = nodeId => {
      const prereqs = prerequisites[nodeId] || [];
      return prereqs.some(prereq => {
        const level = levelOf(prereq);
        return level !== null && level < LOCK_THRESHOLD;
      });
    };

    return { categories, columns, positions, prerequisites, width, height, levelOf, locked };
  }, [nodes, edges, proficiencyById]);

  if (loading) return <p className="muted" role="status">Loading skill graph…</p>;
  if (!layout.columns.length) return <p className="empty">No skill graph is available yet.</p>;

  const { categories, positions, prerequisites, width, height, levelOf, locked } = layout;

  return (
    <div className="skill-graph">
      <svg viewBox={`0 0 ${width} ${height}`} role="presentation" aria-hidden="true" className="skill-graph-svg">
        {categories.map((category, index) => (
          <text key={category} className="graph-column-label" x={80 + index * COL_W} y={height - 24} textAnchor="middle">
            {category.toUpperCase()}
          </text>
        ))}
        {edges.filter(edge => edge.type === "PREREQUISITE_FOR").map((edge, index) => {
          const from = positions[edge.source];
          const to = positions[edge.target];
          if (!from || !to) return null;
          const isLocked = locked(edge.target);
          return (
            <path
              key={`${edge.source}-${edge.target}-${index}`}
              d={`M ${from.x + NODE_R} ${from.y} C ${from.x + NODE_R + 44} ${from.y}, ${to.x - NODE_R - 44} ${to.y}, ${to.x - NODE_R} ${to.y}`}
              className={isLocked ? "graph-edge is-locked" : "graph-edge"}
            />
          );
        })}
        {Object.entries(positions).map(([id, { x, y, node }]) => {
          const level = levelOf(id);
          const isLocked = locked(id);
          const tone = isLocked ? "locked" : level == null ? "unknown" : level >= 75 ? "good" : level >= 45 ? "warn" : "low";
          return (
            <g key={id} className={`graph-node tone-${tone}`} transform={`translate(${x} ${y})`}>
              <circle r={NODE_R} className="graph-node-circle" />
              {isLocked
                ? <text className="graph-node-lock" textAnchor="middle" dominantBaseline="central">🔒</text>
                : <text className="graph-node-value" textAnchor="middle" dominantBaseline="central">{level == null ? "–" : Math.round(level)}</text>}
              <text className="graph-node-label" textAnchor="middle" y={NODE_R + 18}>{node.name}</text>
            </g>
          );
        })}
      </svg>

      <ul className="visually-hidden">
        {nodes.filter(node => node.group === "skill").map(node => (
          <li key={node.id}>
            {node.name} — {categoryOf(node)}
            {levelOf(node.id) != null ? `, ${Math.round(levelOf(node.id))}% proficiency` : ""}
            {locked(node.id) ? ", locked (prerequisites unmet)" : ""}
            {prerequisites[node.id]?.length ? `, requires ${prerequisites[node.id].map(pid => nodes.find(n => n.id === pid)?.name).filter(Boolean).join(", ")}` : ""}
          </li>
        ))}
      </ul>
    </div>
  );
}