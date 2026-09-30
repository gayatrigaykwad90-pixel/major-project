from app.graph.neo4j_client import GraphUnavailable, run

MISSING_PREREQUISITES = """
MATCH (target:Skill {id: $target_skill_id})
MATCH path = (prerequisite:Skill)-[:PREREQUISITE_FOR*1..]->(target)
WHERE NOT EXISTS { MATCH (:Student {id: $student_id})-[:HAS_SKILL]->(prerequisite) }
RETURN DISTINCT prerequisite.id AS skill_id, prerequisite.name AS skill_name, min(length(path)) AS distance
ORDER BY distance, skill_name
"""
SHORTEST_PREREQUISITE_PATH = """
MATCH (source:Skill {id: $from_skill_id}), (target:Skill {id: $target_skill_id})
MATCH path = shortestPath((source)-[:PREREQUISITE_FOR*..20]->(target))
RETURN [node IN nodes(path) | {id: node.id, name: node.name}] AS learning_path
"""
STUDENT_GRAPH = """
MATCH (student:Student {id: $student_id})
OPTIONAL MATCH (student)-[:HAS_SKILL]->(skill:Skill)
OPTIONAL MATCH (skill)-[:PREREQUISITE_FOR]->(prereq:Skill)
OPTIONAL MATCH (career:Career)-[:REQUIRES]->(skill)
WITH student,
     collect(DISTINCT {id: toString(student.id), label: 'Student', name: student.name, group: 'student'}) AS students,
     collect(DISTINCT {id: toString(skill.id), label: 'Skill', name: skill.name, group: 'skill'}) AS skills,
     collect(DISTINCT {id: toString(prereq.id), label: 'Skill', name: prereq.name, group: 'skill'}) AS prereqs,
     collect(DISTINCT {id: toString(career.id), label: 'Career', name: career.name, group: 'career'}) AS careers,
     collect(DISTINCT {source: toString(student.id), target: toString(skill.id), type: 'HAS_SKILL'}) AS has_skill_edges,
     collect(DISTINCT {source: toString(prereq.id), target: toString(skill.id), type: 'PREREQUISITE_FOR'}) AS prerequisite_edges,
     collect(DISTINCT {source: toString(career.id), target: toString(skill.id), type: 'REQUIRES'}) AS career_edges
RETURN [node IN students + skills + prereqs + careers WHERE node.id IS NOT NULL] AS nodes,
       [edge IN has_skill_edges + prerequisite_edges + career_edges WHERE edge.source IS NOT NULL AND edge.target IS NOT NULL] AS edges
"""


def missing_prerequisites(student_id: int, target_skill_id: int) -> list[dict]:
    return run(MISSING_PREREQUISITES, {"student_id": student_id, "target_skill_id": target_skill_id})


def shortest_prerequisite_path(from_skill_id: int, target_skill_id: int) -> list[dict]:
    return run(SHORTEST_PREREQUISITE_PATH, {"from_skill_id": from_skill_id, "target_skill_id": target_skill_id})


def student_graph(student_id: int) -> dict[str, list[dict]]:
    results = run(STUDENT_GRAPH, {"student_id": student_id})
    if not results:
        return {"nodes": [], "edges": []}
    payload = results[0]
    nodes = payload.get("nodes") or []
    edges = payload.get("edges") or []
    return {"nodes": [node for node in nodes if node.get("id") is not None],
            "edges": [edge for edge in edges if edge.get("source") is not None and edge.get("target") is not None]}
