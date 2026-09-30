MATCH (career:Career {id: $career_id})-[edge:REQUIRES]->(skill:Skill)
RETURN skill.id, skill.name, edge.importance, edge.target_proficiency
ORDER BY edge.importance DESC;
