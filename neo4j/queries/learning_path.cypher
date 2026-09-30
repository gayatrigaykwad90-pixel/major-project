// Simplest prerequisite-aware path: unweighted shortest path/BFS.
MATCH (from:Skill {id: $from_skill_id}), (to:Skill {id: $target_skill_id})
MATCH path = shortestPath((from)-[:PREREQUISITE_FOR*..20]->(to))
RETURN [node IN nodes(path) | {id: node.id, name: node.name}] AS learning_path;
