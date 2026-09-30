MATCH (student:Student {id: $student_id})-[edge:HAS_SKILL]->(skill:Skill)
RETURN skill.id, skill.name, edge.proficiency, edge.confidence, edge.freshness
ORDER BY edge.proficiency DESC;
