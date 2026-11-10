from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import not_found
from app.models.career import CareerRole
from app.models.certification import Certification
from app.models.education import Education
from app.models.internship import Internship
from app.models.project import Project
from app.models.student import StudentProfile
from app.models.student_skill import StudentSkill


def get_profile(db: Session, user_id: int) -> StudentProfile:
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))
    if profile is None:
        profile = StudentProfile(user_id=user_id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def update_profile(db: Session, user_id: int, values: dict) -> StudentProfile:
    profile = get_profile(db, user_id)
    career_id = values.get("target_career_id")
    if career_id is not None and db.get(CareerRole, career_id) is None:
        raise not_found("Career")
    for key, value in values.items():
        setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return profile


def onboarding_status(db: Session, profile: StudentProfile) -> dict:
    checks = {
        "has_education":
        db.scalar(select(Education.id).where(Education.student_id == profile.id).limit(1)) is not None,
        "has_project":
        db.scalar(select(Project.id).where(Project.student_id == profile.id).limit(1)) is not None,
        "has_skills":
        db.scalar(select(StudentSkill.id).where(StudentSkill.student_id == profile.id).limit(1)) is not None,
        "has_target_career": profile.target_career_id is not None,
    }
    return {
        **checks,
        "profile_completion_pct": sum(checks.values()) * 25,
        "onboarding_complete": all(checks.values()),
    }


def profile_completion_pct(db: Session, profile: StudentProfile) -> int:
    return onboarding_status(db, profile)["profile_completion_pct"]


def create_education(db: Session, profile: StudentProfile, values: dict) -> Education:
    result = Education(student_id=profile.id, **values)
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


def list_education(db: Session, profile: StudentProfile):
    return db.scalars(select(Education).where(Education.student_id == profile.id).order_by(Education.id)).all()


def create_project(db: Session, profile: StudentProfile, values: dict) -> Project:
    result = Project(student_id=profile.id, **values)
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


def list_projects(db: Session, profile: StudentProfile):
    return db.scalars(select(Project).where(Project.student_id == profile.id).order_by(Project.id)).all()


def create_certification(db: Session, profile: StudentProfile, values: dict) -> Certification:
    result = Certification(student_id=profile.id, **values)
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


def list_certifications(db: Session, profile: StudentProfile):
    return db.scalars(select(Certification).where(Certification.student_id == profile.id).order_by(Certification.id)).all()


def create_internship(db: Session, profile: StudentProfile, values: dict) -> Internship:
    result = Internship(student_id=profile.id, **values)
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


def list_internships(db: Session, profile: StudentProfile):
    return db.scalars(select(Internship).where(Internship.student_id == profile.id).order_by(Internship.id)).all()


def update_owned_resource(db: Session, model, profile: StudentProfile, resource_id: int, values: dict):
    resource = db.scalar(select(model).where(model.id == resource_id, model.student_id == profile.id))
    if resource is None:
        raise not_found(model.__tablename__.removesuffix("s"))
    for key, value in values.items():
        setattr(resource, key, value)
    db.commit()
    db.refresh(resource)
    return resource


def delete_owned_resource(db: Session, model, profile: StudentProfile, resource_id: int) -> None:
    resource = db.scalar(select(model).where(model.id == resource_id, model.student_id == profile.id))
    if resource is None:
        raise not_found(model.__tablename__.removesuffix("s"))
    db.delete(resource)
    db.commit()
