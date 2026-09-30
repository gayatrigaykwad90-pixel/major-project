// Neo4j is a derived projection of PostgreSQL. Do not write user-owned state
// here; graph sync rebuilds these nodes and relationships from Postgres events.
//
// Node labels: Student, Skill, Course, Subject, Project, Certification,
// Internship, Career, University, LearningResource, Job (post-MVP),
// Industry (post-MVP).
//
// Relationships and scoring properties:
// (:Student)-[:HAS_SKILL {proficiency, confidence, freshness}]->(:Skill)
// (:Student)-[:COMPLETED {completed_at, grade}]->(:Course)
// (:Student)-[:WORKED_ON {role, duration_months}]->(:Project)
// (:Student)-[:HAS_CERTIFICATION {issued_at}]->(:Certification)
// (:Student)-[:HAS_EXPERIENCE {duration_months}]->(:Internship)
// (:Project)-[:DEMONSTRATES {weight}]->(:Skill)
// (:Course)-[:TEACHES {weight}]->(:Skill)
// (:LearningResource)-[:TEACHES {weight}]->(:Skill)
// (:Subject)-[:COVERS {weight}]->(:Skill)
// (:Certification)-[:VALIDATES {weight}]->(:Skill)
// (:Skill)-[:PREREQUISITE_FOR {weight}]->(:Skill)
// (:Career)-[:REQUIRES {importance, target_proficiency}]->(:Skill)
// (:Job)-[:REQUIRES {importance}]->(:Skill) // deferred
// (:University)-[:OFFERS]->(:Course)
