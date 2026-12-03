"""Role-scoped dashboard aggregates and personal student summary."""

from collections import Counter

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.assessment import Assessment, AssessmentAttempt
from app.models.career import CareerRole
from app.models.classroom import Classroom
from app.models.learning_resource import LearningResource
from app.models.progress import LearningProgress
from app.models.skill import Skill
from app.models.student import StudentProfile
from app.models.student_skill import SkillEvidence, StudentSkill
from app.services import assessment_service
from app.services.admin_privacy import all_cohorts_reportable, has_reportable_students
from app.services.enrollment_service import count_pending_requests
from app.services.gap_analysis_service import gap_analysis
from app.services.learning_path_service import learning_path
from app.services.readiness_service import readiness
from app.services.recommendation_service import recommendations


def student_dashboard(db: Session, user_id: int) -> dict:
    """Build only from the student profile resolved through the authenticated user."""
    profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))
    if profile is None:
        return {
            "career": None,
            "readiness": None,
            "strengths": [],
            "gaps": [],
            "learn_first": None,
            "learning_path": [],
            "resources": [],
            "evidence": {"count": 0, "by_source": []},
            "assessments": [],
            "progress": {},
        }

    skill_rows = db.execute(
        select(Skill, StudentSkill, func.count(SkillEvidence.id).label("evidence_count"))
        .join(StudentSkill, StudentSkill.skill_id == Skill.id)
        .outerjoin(
            SkillEvidence,
            (SkillEvidence.student_id == profile.id) & (SkillEvidence.skill_id == Skill.id),
        )
        .where(StudentSkill.student_id == profile.id)
        .group_by(Skill.id, StudentSkill.id)
        .order_by(StudentSkill.proficiency.desc(), Skill.name)
    ).all()
    skills = [
        {
            "skill_id": skill.id,
            "skill_name": skill.name,
            "proficiency": float(student_skill.proficiency),
            "confidence": float(student_skill.confidence),
            "status": student_skill.status,
            "evidence_count": count,
        }
        for skill, student_skill, count in skill_rows
    ]
    gaps = (
        gap_analysis(db, profile.id, profile.target_career_id) if profile.target_career_id else []
    )
    path = learning_path(db, user_id)
    progress_rows = db.execute(
        select(LearningProgress.status, func.count(LearningProgress.id))
        .where(LearningProgress.student_id == profile.id)
        .group_by(LearningProgress.status)
    ).all()
    evidence_sources = db.execute(
        select(SkillEvidence.source_table, func.count(SkillEvidence.id))
        .where(SkillEvidence.student_id == profile.id)
        .group_by(SkillEvidence.source_table)
        .order_by(SkillEvidence.source_table)
    ).all()
    evidence_count = sum(count for _, count in evidence_sources)
    career = db.get(CareerRole, profile.target_career_id) if profile.target_career_id else None
    first = path[0] if path else None
    return {
        "career": {"career_id": career.id, "name": career.name} if career else None,
        "readiness": readiness(db, user_id),
        "strengths": [row for row in skills if row["proficiency"] > 0][:5],
        "gaps": sorted(gaps, key=lambda row: -row.get("importance", 0))[:5],
        "learn_first": first,
        "learning_path": path[:5],
        "resources": recommendations(db, user_id, limit=5),
        "evidence": {
            "count": evidence_count,
            "by_source": [{"source": source, "count": count} for source, count in evidence_sources],
        },
        "assessments": assessment_service.list_student_assessments(db, user_id)
        if profile.classroom_id is not None
        else [],
        "progress": {status: count for status, count in progress_rows},
    }


def teacher_dashboard(db: Session, teacher_id: int) -> dict:
    """Aggregate classroom signals, with every learner query constrained to this teacher."""
    classrooms = db.execute(
        select(Classroom.id, Classroom.name, func.count(StudentProfile.id), CareerRole.name)
        .outerjoin(StudentProfile, StudentProfile.classroom_id == Classroom.id)
        .outerjoin(CareerRole, CareerRole.id == Classroom.career_role_id)
        .where(Classroom.teacher_user_id == teacher_id)
        .group_by(Classroom.id, Classroom.name, CareerRole.name)
        .order_by(Classroom.name)
    ).all()
    classroom_ids = [row[0] for row in classrooms]
    profiles = (
        db.scalars(
            select(StudentProfile).where(StudentProfile.classroom_id.in_(classroom_ids))
        ).all()
        if classroom_ids
        else []
    )
    readiness_rows = [readiness(db, profile.user_id) for profile in profiles]
    gaps_by_skill: Counter[str] = Counter()
    support = []
    progress_counts: Counter[str] = Counter()
    evidence_sources: Counter[str] = Counter()
    for profile, current in zip(profiles, readiness_rows, strict=True):
        if current["score"] < 50:
            support.append(
                {
                    "student_id": profile.id,
                    "readiness": current["score"],
                    "status": current["status"],
                }
            )
        for gap in current["gaps"]:
            if gap["bucket"] != "strong":
                gaps_by_skill[gap["skill_name"]] += 1
        for status, count in db.execute(
            select(LearningProgress.status, func.count(LearningProgress.id))
            .where(LearningProgress.student_id == profile.id)
            .group_by(LearningProgress.status)
        ):
            progress_counts[status] += count
        for source, count in db.execute(
            select(SkillEvidence.source_table, func.count(SkillEvidence.id))
            .where(SkillEvidence.student_id == profile.id)
            .group_by(SkillEvidence.source_table)
        ):
            evidence_sources[source] += count

    skill_aggregates = (
        db.execute(
            select(Skill.name, func.count(StudentSkill.id), func.avg(StudentSkill.proficiency))
            .join(StudentSkill, StudentSkill.skill_id == Skill.id)
            .join(StudentProfile, StudentProfile.id == StudentSkill.student_id)
            .where(StudentProfile.classroom_id.in_(classroom_ids))
            .group_by(Skill.id, Skill.name)
            .order_by(func.count(StudentSkill.id).desc(), Skill.name)
        ).all()
        if classroom_ids
        else []
    )

    assessment_rows = db.execute(
        select(
            Assessment.id,
            Assessment.title,
            Skill.name,
            Classroom.name,
            func.count(AssessmentAttempt.id),
            func.avg(AssessmentAttempt.percentage),
        )
        .join(Classroom, Classroom.id == Assessment.classroom_id)
        .join(Skill, Skill.id == Assessment.skill_id)
        .outerjoin(
            AssessmentAttempt,
            (AssessmentAttempt.assessment_id == Assessment.id)
            & (AssessmentAttempt.status == "graded"),
        )
        .where(Classroom.teacher_user_id == teacher_id)
        .group_by(Assessment.id, Assessment.title, Skill.name, Classroom.name)
        .order_by(Assessment.updated_at.desc())
    ).all()
    attempts = db.execute(
        select(func.count(AssessmentAttempt.id), func.avg(AssessmentAttempt.percentage))
        .join(Assessment, Assessment.id == AssessmentAttempt.assessment_id)
        .join(Classroom, Classroom.id == Assessment.classroom_id)
        .where(Classroom.teacher_user_id == teacher_id, AssessmentAttempt.status == "graded")
    ).one()
    return {
        "classrooms": [
            {
                "classroom_id": room_id,
                "name": name,
                "student_count": count,
                "career_role": career_role,
            }
            for room_id, name, count, career_role in classrooms
        ],
        "student_count": len(profiles),
        "average_readiness": round(
            sum(row["score"] for row in readiness_rows) / len(readiness_rows), 2
        )
        if readiness_rows
        else None,
        "support_students": support,
        "skill_signals": [
            {
                "skill_name": name,
                "student_count": count,
                "average_proficiency": round(float(avg or 0), 2),
            }
            for name, count, avg in skill_aggregates
        ],
        "common_gaps": [
            {"skill_name": name, "student_count": count}
            for name, count in gaps_by_skill.most_common(8)
        ],
        "learning_progress": dict(progress_counts),
        "evidence_sources": [
            {"source": name, "count": count} for name, count in sorted(evidence_sources.items())
        ],
        "assessment_summary": {
            "assessment_count": len(assessment_rows),
            "graded_attempt_count": int(attempts[0] or 0),
            "average_percentage": round(float(attempts[1]), 2) if attempts[1] is not None else None,
            "assessments": [
                {
                    "title": title,
                    "skill_name": skill,
                    "classroom_name": room,
                    "graded_attempts": count,
                    "average_percentage": round(float(avg), 2) if avg is not None else None,
                }
                for _, title, skill, room, count, avg in assessment_rows
            ],
        },
    }


def admin_dashboard(db: Session) -> dict:
    """Organization aggregates only; no student identifiers or individual records."""
    from app.api.routes.admin import analytics_overview, career_analytics

    overview = analytics_overview(db)
    careers = career_analytics(db)
    gap_counts = Counter()
    for row in careers:
        for gap in row["common_missing_skills"]:
            gap_counts[gap["skill_name"]] += gap["student_count"]
    per_student_assessment_scores = (
        select(
            AssessmentAttempt.student_id.label("student_id"),
            func.avg(AssessmentAttempt.percentage),
        )
        .where(AssessmentAttempt.status == "graded")
        .group_by(AssessmentAttempt.student_id)
        .subquery()
    )
    assessment_count = db.scalar(select(func.count(Assessment.id))) or 0
    published_assessment_count = db.scalar(
        select(func.count(Assessment.id)).where(Assessment.status == "published")
    ) or 0
    graded_student_count, average_percentage = db.execute(
        select(
            func.count(per_student_assessment_scores.c.student_id),
            func.avg(per_student_assessment_scores.c.avg),
        )
    ).one()
    active_students = db.scalar(
        select(func.count(func.distinct(LearningProgress.student_id)))
    ) or 0
    skill_signal_rows = db.execute(
        select(
            Skill.name,
            func.count(func.distinct(StudentSkill.student_id)),
            func.avg(StudentSkill.proficiency),
        )
        .join(StudentSkill, StudentSkill.skill_id == Skill.id)
        .group_by(Skill.id, Skill.name)
        .order_by(func.count(StudentSkill.id).desc(), Skill.name)
    ).all()
    skill_signals = (
        skill_signal_rows[:8]
        if all_cohorts_reportable(row[1] for row in skill_signal_rows)
        else []
    )
    total_careers = db.scalar(select(func.count(CareerRole.id))) or 0
    total_skills = db.scalar(select(func.count(Skill.id))) or 0
    total_resources = db.scalar(select(func.count(LearningResource.id))) or 0
    pending_requests = count_pending_requests(db)
    return {
        **overview,
        "total_careers": total_careers,
        "total_skills": total_skills,
        "total_resources": total_resources,
        "pending_enrollment_requests": pending_requests,
        "career_readiness": careers,
        "aggregate_skill_gaps": [
            {"skill_name": name, "student_count": count}
            for name, count in gap_counts.most_common(8)
        ],
        "skill_signals": [
            {
                "skill_name": name,
                "student_count": count,
                "average_proficiency": round(float(avg or 0), 2),
            }
            for name, count, avg in skill_signals
        ],
        "assessment_summary": {
            "assessment_count": int(assessment_count),
            "published_assessment_count": int(published_assessment_count),
            "graded_student_count": int(graded_student_count)
            if has_reportable_students(int(graded_student_count or 0))
            else None,
            "average_percentage": round(float(average_percentage), 2)
            if has_reportable_students(int(graded_student_count or 0))
            and average_percentage is not None
            else None,
        },
        "learning_activity": {
            "students_with_activity": int(active_students)
            if has_reportable_students(int(active_students))
            else None,
        },
        "trends": None,
        "trend_note": "Historical dashboard snapshots are not stored, so time-series trends are unavailable.",
    }
