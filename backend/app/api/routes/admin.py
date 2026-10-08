from fastapi import APIRouter, Depends
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.career import CareerRole, CareerSkill
from app.models.classroom import Classroom
from app.models.skill import Skill
from app.models.student import StudentProfile
from app.models.student_skill import StudentSkill
from app.models.user import User
from app.services.dashboard_service import admin_dashboard

router = APIRouter(prefix="/admin/analytics", tags=["admin-analytics"])


@router.get("/dashboard")
def dashboard(
    db: Session = Depends(get_db), _admin: User = Depends(require_role("placement_admin"))
):
    return admin_dashboard(db)


def _readiness_component(target, proficiency):
    ratio = func.coalesce(proficiency, 0.0) / 100.0 / func.nullif(target, 0.0)
    return case((target <= 0, 1.0), (ratio >= 1.0, 1.0), else_=ratio)


@router.get("/careers")
def career_analytics(
    db: Session = Depends(get_db), _admin: User = Depends(require_role("placement_admin"))
):
    component = _readiness_component(CareerSkill.target_proficiency, StudentSkill.proficiency)
    readiness_query = (
        select(
            CareerRole.id,
            CareerRole.name,
            func.count(func.distinct(StudentProfile.id)).label("student_count"),
            (
                100.0
                * func.sum(CareerSkill.importance * component)
                / func.nullif(func.sum(CareerSkill.importance), 0)
            ).label("average_readiness"),
        )
        .outerjoin(StudentProfile, StudentProfile.target_career_id == CareerRole.id)
        .outerjoin(CareerSkill, CareerSkill.career_id == CareerRole.id)
        .outerjoin(
            StudentSkill,
            (StudentSkill.student_id == StudentProfile.id)
            & (StudentSkill.skill_id == CareerSkill.skill_id),
        )
        .group_by(CareerRole.id, CareerRole.name)
        .order_by(CareerRole.name)
    )
    results = db.execute(readiness_query).all()
    missing_count = func.count(StudentProfile.id)
    missing_query = (
        select(
            StudentProfile.target_career_id.label("career_id"),
            Skill.name.label("skill_name"),
            missing_count.label("student_count"),
        )
        .join(CareerSkill, CareerSkill.career_id == StudentProfile.target_career_id)
        .join(Skill, Skill.id == CareerSkill.skill_id)
        .outerjoin(
            StudentSkill,
            (StudentSkill.student_id == StudentProfile.id) & (StudentSkill.skill_id == Skill.id),
        )
        .where(
            (func.coalesce(StudentSkill.proficiency, 0.0) / 100.0) < CareerSkill.target_proficiency
        )
        .group_by(StudentProfile.target_career_id, Skill.id, Skill.name)
    )
    missing = {}
    for career_id, skill_name, student_count in db.execute(missing_query):
        missing.setdefault(career_id, []).append(
            {"skill_name": skill_name, "student_count": student_count}
        )
    for skills in missing.values():
        skills.sort(key=lambda item: (-item["student_count"], item["skill_name"].casefold()))
    return [
        {
            "career_id": career_id,
            "career_name": name,
            "target_student_count": count,
            "average_readiness": round(float(readiness or 0.0), 2),
            "common_missing_skills": missing.get(career_id, [])[:5],
        }
        for career_id, name, count, readiness in results
    ]


@router.get("/overview")
def analytics_overview(
    db: Session = Depends(get_db), _admin: User = Depends(require_role("placement_admin"))
):
    total_students = db.scalar(select(func.count(StudentProfile.id))) or 0
    total_teachers = db.scalar(select(func.count(User.id)).where(User.role == "teacher")) or 0
    total_classrooms = db.scalar(select(func.count(Classroom.id))) or 0
    distribution_query = (
        select(
            CareerRole.name.label("career_name"),
            func.count(StudentProfile.id).label("student_count"),
        )
        .outerjoin(StudentProfile, StudentProfile.target_career_id == CareerRole.id)
        .group_by(CareerRole.id, CareerRole.name)
        .order_by(CareerRole.name)
    )
    return {
        "total_students": total_students,
        "total_teachers": total_teachers,
        "total_classrooms": total_classrooms,
        "career_distribution": [
            {"career_name": name, "student_count": count}
            for name, count in db.execute(distribution_query)
        ],
    }


@router.get("/classrooms")
def classroom_analytics(
    db: Session = Depends(get_db), _admin: User = Depends(require_role("placement_admin"))
):
    """Org-level class sizes. Aggregate-only by the access-control contract: no student or user names."""
    rows = db.execute(
        select(Classroom.id, Classroom.name, func.count(StudentProfile.id).label("student_count"))
        .outerjoin(StudentProfile, StudentProfile.classroom_id == Classroom.id)
        .group_by(Classroom.id, Classroom.name)
        .order_by(Classroom.name)
    ).all()
    return [
        {"classroom_id": classroom_id, "name": name, "student_count": count}
        for classroom_id, name, count in rows
    ]
