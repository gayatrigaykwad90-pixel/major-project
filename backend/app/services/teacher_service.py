"""Teacher operations scoped to classrooms owned by the current teacher."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import not_found
from app.models.career import CareerRole
from app.models.classroom import Classroom
from app.models.skill import Skill
from app.models.student import StudentProfile
from app.models.teacher_note import TeacherNote
from app.models.user import User
from app.services.gap_analysis_service import gap_analysis
from app.services.readiness_service import readiness
from app.services.recommendation_service import recommendations


def _owned_student(db: Session, teacher_id: int, student_id: int) -> StudentProfile:
    student = db.scalar(select(StudentProfile).join(Classroom, Classroom.id == StudentProfile.classroom_id)
                        .where(StudentProfile.id == student_id, Classroom.teacher_user_id == teacher_id))
    if student is None:
        raise not_found("Student")
    return student


def list_classrooms(db: Session, teacher_id: int) -> list[dict]:
    """Classrooms owned by this teacher, with roster sizes — never another teacher's rows."""
    rows = db.execute(select(Classroom, func.count(StudentProfile.id), CareerRole.name)
                      .outerjoin(StudentProfile, StudentProfile.classroom_id == Classroom.id)
                      .outerjoin(CareerRole, CareerRole.id == Classroom.career_role_id)
                      .where(Classroom.teacher_user_id == teacher_id)
                      .group_by(Classroom.id, CareerRole.name).order_by(Classroom.name)).all()
    return [{"classroom_id": classroom.id, "name": classroom.name, "student_count": count,
             "career_role": career_role}
            for classroom, count, career_role in rows]


def list_students(db: Session, teacher_id: int) -> list[dict]:
    rows = db.execute(select(StudentProfile, User).join(Classroom, Classroom.id == StudentProfile.classroom_id)
                      .join(User, User.id == StudentProfile.user_id)
                      .where(Classroom.teacher_user_id == teacher_id).order_by(User.full_name)).all()
    result = []
    for profile, user in rows:
        current = readiness(db, user.id)
        gaps = gap_analysis(db, profile.id, profile.target_career_id) if profile.target_career_id else []
        result.append({"student_id": profile.id, "full_name": user.full_name, "email": user.email,
                       "career_id": profile.target_career_id, "readiness": current["score"],
                       "status": current["status"], "top_gaps": sorted(gaps, key=lambda row: -row["importance"])[:5]})
    return result


def student_detail(db: Session, teacher_id: int, student_id: int) -> dict:
    profile = _owned_student(db, teacher_id, student_id)
    user = db.get(User, profile.user_id)
    gaps = gap_analysis(db, profile.id, profile.target_career_id) if profile.target_career_id else []
    return {"student_id": profile.id, "full_name": user.full_name,
            "readiness": readiness(db, user.id), "gaps": gaps,
            "recommendations": recommendations(db, user.id)}


def create_note(db: Session, teacher_id: int, student_id: int, note: str, skill_id: int | None) -> TeacherNote:
    profile = _owned_student(db, teacher_id, student_id)
    if skill_id is not None and db.get(Skill, skill_id) is None:
        raise not_found("Skill")
    entry = TeacherNote(teacher_id=teacher_id, student_id=profile.id, skill_id=skill_id, note=note.strip())
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def list_notes(db: Session, teacher_id: int, student_id: int) -> list[TeacherNote]:
    profile = _owned_student(db, teacher_id, student_id)
    return db.scalars(select(TeacherNote).where(TeacherNote.teacher_id == teacher_id,
                      TeacherNote.student_id == profile.id).order_by(TeacherNote.created_at.desc(), TeacherNote.id.desc())).all()
