// Missing prerequisites for a target skill, given a student's current graph.
MATCH (target:Skill {id: $target_skill_id})
MATCH path = (prerequisite:Skill)-[:PREREQUISITE_FOR*1..]->(target)
WHERE NOT EXISTS {
  MATCH (:Student {id: $student_id})-[:HAS_SKILL]->(prerequisite)
}
RETURN DISTINCT prerequisite.id AS skill_id, prerequisite.name AS skill_name,
       min(length(path)) AS distance
ORDER BY distance, skill_name;
