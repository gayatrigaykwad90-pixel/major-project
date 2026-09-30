import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.graph.neo4j_client import GraphUnavailable, health_check, run
from app.models.career import CareerRole, CareerSkill
from app.models.skill import Skill, SkillPrerequisite
from app.models.student import StudentProfile
from app.models.student_skill import StudentSkill
from app.models.user import User

logger = logging.getLogger(__name__)

def upsert_skill_node(skill: Skill) -> None:
    run("MERGE (s:Skill {id: $id}) SET s.name = $name, s.category = $category",
        {"id": skill.id, "name": skill.name, "category": skill.category})

def upsert_career_node(career: CareerRole) -> None:
    run("MERGE (c:Career {id: $id}) SET c.name = $name, c.description = $description",
        {"id": career.id, "name": career.name, "description": career.description})

def upsert_student_node(profile: StudentProfile, user: User | None) -> None:
    run("MERGE (s:Student {id: $id}) SET s.name = $name",
        {"id": profile.id, "name": (user.full_name if user else f"Student {profile.id}")})

def upsert_prerequisite_edge(prerequisite: SkillPrerequisite) -> None:
    run("""MATCH (before:Skill {id: $before_id}), (after:Skill {id: $after_id})
           MERGE (before)-[r:PREREQUISITE_FOR]->(after) SET r.weight = $weight""",
        {"before_id": prerequisite.prerequisite_skill_id, "after_id": prerequisite.skill_id, "weight": prerequisite.weight})

def upsert_has_skill_edge(student_id: int, cache: StudentSkill) -> None:
    run("""MATCH (student:Student {id: $student_id}), (skill:Skill {id: $skill_id})
           MERGE (student)-[r:HAS_SKILL]->(skill)
           SET r.proficiency = $proficiency, r.confidence = $confidence,
               r.freshness = $freshness, r.status = $status""",
        {"student_id": student_id, "skill_id": cache.skill_id, "proficiency": cache.proficiency,
         "confidence": cache.confidence, "freshness": cache.freshness, "status": cache.status})

def sync_student_skills(db: Session, student_id: int) -> bool:
    """Best-effort projection; failures do not affect the Postgres transaction."""
    try:
        profile = db.get(StudentProfile, student_id)
        if profile is None:
            return False
        user = db.get(User, profile.user_id)
        upsert_student_node(profile, user)
        cached_skills = list(db.scalars(select(StudentSkill).where(StudentSkill.student_id == student_id)))
        skill_ids = [cached.skill_id for cached in cached_skills]
        run("""MATCH (student:Student {id: $student_id})-[edge:HAS_SKILL]->(skill:Skill)
             WHERE NOT skill.id IN $skill_ids
             DELETE edge""", {"student_id": student_id, "skill_ids": skill_ids})
        for cached in cached_skills:
            upsert_has_skill_edge(student_id, cached)
        return True
    except (GraphUnavailable, Exception) as exc:
        logger.warning("Student graph sync skipped: %s", exc)
        return False

def sync_reference_graph(db: Session) -> bool:
    try:
        for skill in db.scalars(select(Skill)):
            upsert_skill_node(skill)
        for prerequisite in db.scalars(select(SkillPrerequisite)):
            upsert_prerequisite_edge(prerequisite)
        for career in db.scalars(select(CareerRole)):
            upsert_career_node(career)
        for edge in db.scalars(select(CareerSkill)):
            run("""MATCH (career:Career {id: $career_id}), (skill:Skill {id: $skill_id})
                   MERGE (career)-[r:REQUIRES]->(skill)
                   SET r.importance = $importance, r.target_proficiency = $target_proficiency""",
                {"career_id": edge.career_id, "skill_id": edge.skill_id, "importance": edge.importance,
                 "target_proficiency": edge.target_proficiency})
        return True
    except (GraphUnavailable, Exception) as exc:
        logger.warning("Reference graph sync skipped: %s", exc)
        return False

def initialize_schema() -> bool:
    """Apply idempotent constraints/indexes when Neo4j is configured and online."""
    if not health_check():
        return False
    try:
        directory = Path(settings.neo4j_scripts_dir)
        for filename in ("constraints.cypher", "indexes.cypher"):
            script = (directory / filename).read_text()
            statements = [part.strip() for part in script.split(";") if part.strip() and not part.strip().startswith("//")]
            for statement in statements:
                run(statement)
        return True
    except Exception as exc:
        logger.warning("Neo4j schema initialization skipped: %s", exc)
        return False
