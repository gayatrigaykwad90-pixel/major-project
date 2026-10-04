import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.graph.graph_queries import student_graph
from app.graph.neo4j_client import GraphUnavailable
from app.models.career import CareerRole, CareerSkill
from app.models.skill import Skill, SkillPrerequisite
from app.models.student import StudentProfile
from app.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/graph", tags=["graph"])


@router.get("/skills")
def skill_graph(db: Session = Depends(get_db), _=Depends(get_current_user)):
    nodes = [{"id": f"skill:{skill.id}", "label": "Skill", "name": skill.name,
              "category": skill.category, "group": "skill"}
             for skill in db.scalars(select(Skill).order_by(Skill.name))]
    nodes.extend({"id": f"career:{career.id}", "label": "Career", "name": career.name, "group": "career"}
                 for career in db.scalars(select(CareerRole).order_by(CareerRole.name)))
    edges = [{"source": f"skill:{edge.prerequisite_skill_id}", "target": f"skill:{edge.skill_id}",
              "type": "PREREQUISITE_FOR"}
             for edge in db.scalars(select(SkillPrerequisite).order_by(SkillPrerequisite.id))]
    edges.extend({"source": f"career:{edge.career_id}", "target": f"skill:{edge.skill_id}", "type": "REQUIRES"}
                 for edge in db.scalars(select(CareerSkill).order_by(CareerSkill.id)))
    return {"nodes": nodes, "edges": edges}


@router.get("/student/{student_id}")
def student_graph_route(student_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    profile = db.scalar(select(StudentProfile).where(
        StudentProfile.id == student_id, StudentProfile.user_id == user.id
    ))
    if profile is None:
        return {"nodes": [], "edges": []}
    try:
        return student_graph(student_id)
    except GraphUnavailable:
        logger.warning("Neo4j unavailable while serving student graph for student_id=%s", student_id)
        return {"nodes": [], "edges": []}
    except Exception:
        logger.exception("Student graph query failed for student_id=%s", student_id)
        return {"nodes": [], "edges": []}
