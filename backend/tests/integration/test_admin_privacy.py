from uuid import uuid4

from sqlalchemy import select

from app.api.routes import admin as admin_routes
from app.database import SessionLocal, get_db
from app.main import app
from app.models.assessment import Assessment, AssessmentAttempt
from app.models.career import CareerRole, CareerSkill
from app.models.classroom import Classroom
from app.models.skill import Skill
from app.models.student import StudentProfile
from app.models.student_skill import StudentSkill
from app.models.user import User


def _register_student(client, suffix: str, index: int) -> dict:
    email = f"admin-privacy-{suffix}-{index}@example.com"
    response = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "secure-password",
            "full_name": f"Privacy Test {suffix}-{index}",
        },
    )
    assert response.status_code == 201, response.text
    return {"email": email, **response.json()}


class _AggregateQueryResult:
    def one(self):
        return 0, None

    def all(self):
        return []


class _AggregateOnlySession:
    """Minimal database double for exact cohort-size API boundary cases."""

    def __init__(self, student_count: int, admin_user: User):
        self.student_count = student_count
        self.admin_user = admin_user
        self.scalar_calls = 0

    def get(self, model, _identity):
        return self.admin_user if model is User else None

    def scalar(self, _statement):
        self.scalar_calls += 1
        return self.student_count if self.scalar_calls == 1 else 0

    def execute(self, _statement):
        return _AggregateQueryResult()


def test_admin_overview_and_dashboard_suppress_sub_five_headcounts(
    client, admin, monkeypatch
) -> None:
    with SessionLocal() as db:
        admin_user = db.scalar(select(User).where(User.email == admin["email"]))
        assert admin_user is not None

    for count in (0, 1, 4, 5, 12):
        fake_db = _AggregateOnlySession(count, admin_user)
        monkeypatch.setattr(admin_routes, "_career_cohorts_reportable", lambda _db: False)
        monkeypatch.setitem(app.dependency_overrides, get_db, lambda db=fake_db: db)

        overview = client.get("/api/admin/analytics/overview", headers=admin["headers"])
        # Each HTTP request gets a fresh real Session; reset the double to
        # model that lifecycle before exercising the dashboard request.
        fake_db.scalar_calls = 0
        dashboard = client.get("/api/admin/analytics/dashboard", headers=admin["headers"])

        expected = count if count == 0 or count >= 5 else None
        assert overview.status_code == 200
        assert overview.json()["total_students"] == expected
        assert dashboard.status_code == 200
        assert dashboard.json()["total_students"] == expected


def test_admin_suppresses_small_partition_across_analytics(
    client, admin, reference_data
) -> None:
    suffix = uuid4().hex
    students = [_register_student(client, suffix, index) for index in range(4)]
    user_ids = []
    with SessionLocal() as db:
        career = CareerRole(name=f"Small Cohort {suffix}", description="Test cohort")
        db.add(career)
        db.flush()
        for account in students:
            profile = db.scalar(
                select(StudentProfile).join(User).where(User.email == account["email"])
            )
            assert profile is not None
            profile.target_career_id = career.id
            user_ids.append(profile.user_id)
        owner = db.scalar(select(User).where(User.email == admin["email"]))
        classroom = Classroom(name=f"Small Class {suffix}", teacher_user_id=owner.id)
        db.add(classroom)
        db.flush()
        assessment = Assessment(
            title=f"Small assessment cohort {suffix}",
            skill_id=reference_data["skill_ids"]["Python"],
            classroom_id=classroom.id,
            created_by=owner.id,
        )
        db.add(assessment)
        db.flush()
        for profile in db.scalars(select(StudentProfile).where(StudentProfile.user_id.in_(user_ids))):
            profile.classroom_id = classroom.id
        student_profiles = db.scalars(
            select(StudentProfile).where(StudentProfile.user_id.in_(user_ids))
        ).all()
        attempts = [
            AssessmentAttempt(
                assessment_id=assessment.id,
                student_id=profile.id,
                status="graded",
                percentage=90.0,
            )
            for profile in student_profiles
        ]
        db.add_all(attempts)
        db.flush()
        attempt_id = attempts[0].id
        classroom_id, career_id, assessment_id = classroom.id, career.id, assessment.id
        db.commit()
    try:
        headers = admin["headers"]
        overview = client.get("/api/admin/analytics/overview", headers=headers).json()
        careers = client.get("/api/admin/analytics/careers", headers=headers).json()
        dashboard = client.get("/api/admin/analytics/dashboard", headers=headers).json()
        classrooms = client.get("/api/admin/analytics/classrooms", headers=headers).json()

        assert overview["career_distribution"] == []
        assert careers == []
        assert dashboard["career_readiness"] == []
        assert dashboard["aggregate_skill_gaps"] == []
        assert dashboard["assessment_summary"]["graded_student_count"] is None
        assert dashboard["assessment_summary"]["average_percentage"] is None
        assert classrooms == []
        assert client.get(
            f"/api/assessments/attempts/{attempt_id}", headers=headers
        ).status_code == 403
    finally:
        with SessionLocal() as db:
            db.query(AssessmentAttempt).filter(
                AssessmentAttempt.assessment_id == assessment_id
            ).delete()
            db.query(Assessment).filter(Assessment.id == assessment_id).delete()
            db.query(StudentProfile).filter(StudentProfile.user_id.in_(user_ids)).delete(
                synchronize_session=False
            )
            db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
            db.query(Classroom).filter(Classroom.id == classroom_id).delete()
            db.query(CareerRole).filter(CareerRole.id == career_id).delete()
            db.commit()


def test_admin_keeps_career_aggregates_at_minimum_cohort(client, admin) -> None:
    suffix = uuid4().hex
    students = [_register_student(client, suffix, index) for index in range(5)]
    student_user_ids = []
    with SessionLocal() as db:
        career = CareerRole(name=f"Reportable Cohort {suffix}", description="Test cohort")
        skill = Skill(name=f"Privacy Skill {suffix}", category="technical", aliases=[])
        low_skill = Skill(name=f"Privacy Skill Low Cell {suffix}", category="technical", aliases=[])
        db.add_all([career, skill, low_skill])
        db.flush()
        db.add_all([
            CareerSkill(
                career_id=career.id,
                skill_id=skill.id,
                importance=1.0,
                target_proficiency=0.8,
            ),
            CareerSkill(
                career_id=career.id,
                skill_id=low_skill.id,
                importance=1.0,
                target_proficiency=0.8,
            ),
        ])
        admin_user = db.scalar(select(User).where(User.email == admin["email"]))
        existing_profiles = db.scalars(select(StudentProfile)).all()
        original_careers = {profile.id: profile.target_career_id for profile in existing_profiles}
        original_classrooms = {profile.id: profile.classroom_id for profile in existing_profiles}
        for profile in existing_profiles:
            profile.target_career_id = career.id
        for account in students:
            profile = db.scalar(
                select(StudentProfile).join(User).where(
                    User.email == account["email"]
                )
            )
            assert profile is not None
            profile.target_career_id = career.id
            student_user_ids.append(profile.user_id)
        all_profiles = db.scalars(select(StudentProfile)).all()
        four_person_gap = {profile.id for profile in all_profiles[:4]}
        five_person_gap = {profile.id for profile in all_profiles[:5]}
        db.add_all(
            StudentSkill(
                student_id=profile.id,
                skill_id=skill.id,
                proficiency=100.0,
                confidence=100.0,
                freshness=1.0,
                status="evidence_supported",
            )
            for profile in all_profiles
            if profile.id not in four_person_gap
        )
        db.add_all(
            StudentSkill(
                student_id=profile.id,
                skill_id=low_skill.id,
                proficiency=100.0,
                confidence=100.0,
                freshness=1.0,
                status="evidence_supported",
            )
            for profile in all_profiles
            if profile.id not in five_person_gap
        )
        assessment_classroom = Classroom(
            name=f"Assessment Privacy {suffix}", teacher_user_id=admin_user.id
        )
        db.add(assessment_classroom)
        db.flush()
        for profile in all_profiles:
            profile.classroom_id = assessment_classroom.id
        assessment = Assessment(
            title=f"Aggregate assessment {suffix}",
            skill_id=skill.id,
            career_id=career.id,
            classroom_id=assessment_classroom.id,
            created_by=admin_user.id,
            status="published",
        )
        db.add(assessment)
        db.flush()
        attempts = [
            AssessmentAttempt(
                assessment_id=assessment.id,
                student_id=profile.id,
                status="graded",
                percentage=70.0,
            )
            for profile in all_profiles
        ]
        db.add_all(attempts)
        db.flush()
        attempt_id = attempts[0].id
        career_id, skill_id, low_skill_id = career.id, skill.id, low_skill.id
        expand_gap_profile_id = all_profiles[4].id
        assessment_id, classroom_id = assessment.id, assessment_classroom.id
        db.commit()
    try:
        headers = admin["headers"]
        career_rows = client.get("/api/admin/analytics/careers", headers=headers).json()
        row = next(item for item in career_rows if item["career_id"] == career_id)
        assert row["target_student_count"] >= 5
        assert row["average_readiness"] is not None
        # Four students have the gap; the entire skill breakdown must be
        # suppressed, including the duplicate dashboard aggregate.
        assert row["common_missing_skills"] == []

        overview = client.get("/api/admin/analytics/overview", headers=headers).json()
        assert any(item["career_name"] == f"Reportable Cohort {suffix}" for item in overview["career_distribution"])
        classroom_rows = client.get("/api/admin/analytics/classrooms", headers=headers).json()
        classroom_row = next(item for item in classroom_rows if item["classroom_id"] == classroom_id)
        assert classroom_row["student_count"] >= 5
        dashboard = client.get("/api/admin/analytics/dashboard", headers=headers).json()
        assert any(item["career_id"] == career_id for item in dashboard["career_readiness"])
        assert dashboard["aggregate_skill_gaps"] == []

        with SessionLocal() as db:
            student_skill = db.scalar(
                select(StudentSkill).where(
                    StudentSkill.student_id == expand_gap_profile_id,
                    StudentSkill.skill_id == skill_id,
                )
            )
            assert student_skill is not None
            student_skill.proficiency = 0.0
            db.commit()
        reportable = client.get("/api/admin/analytics/careers", headers=headers).json()
        reportable_row = next(item for item in reportable if item["career_id"] == career_id)
        assert {
            item["skill_name"]: item["student_count"]
            for item in reportable_row["common_missing_skills"]
        } == {
            f"Privacy Skill {suffix}": 5,
            f"Privacy Skill Low Cell {suffix}": 5,
        }
        updated_dashboard = client.get("/api/admin/analytics/dashboard", headers=headers).json()
        assert {
            item["skill_name"]: item["student_count"]
            for item in updated_dashboard["aggregate_skill_gaps"]
        } == {
            f"Privacy Skill {suffix}": 5,
            f"Privacy Skill Low Cell {suffix}": 5,
        }
        summary = dashboard["assessment_summary"]
        assert summary["graded_student_count"] >= 5
        assert 0.0 <= summary["average_percentage"] <= 100.0
        assert "graded_attempt_count" not in summary
        assert client.get(
            f"/api/assessments/attempts/{attempt_id}", headers=headers
        ).status_code == 403
        assert client.get(
            f"/api/teacher/assessments/{assessment_id}/results", headers=headers
        ).status_code == 403
    finally:
        with SessionLocal() as db:
            for profile_id, target_career_id in original_careers.items():
                profile = db.get(StudentProfile, profile_id)
                if profile is not None:
                    profile.target_career_id = target_career_id
            db.query(AssessmentAttempt).filter(
                AssessmentAttempt.assessment_id == assessment_id
            ).delete()
            db.query(Assessment).filter(Assessment.id == assessment_id).delete()
            db.query(StudentSkill).filter(
                StudentSkill.skill_id.in_([skill_id, low_skill_id])
            ).delete()
            for profile_id, original_classroom_id in original_classrooms.items():
                profile = db.get(StudentProfile, profile_id)
                if profile is not None:
                    profile.classroom_id = original_classroom_id
            db.flush()
            db.query(Classroom).filter(Classroom.id == classroom_id).delete()
            db.query(StudentProfile).filter(StudentProfile.user_id.in_(student_user_ids)).delete(
                synchronize_session=False
            )
            db.query(User).filter(User.id.in_(student_user_ids)).delete(synchronize_session=False)
            db.query(CareerSkill).filter(CareerSkill.career_id == career_id).delete()
            db.query(CareerRole).filter(CareerRole.id == career_id).delete()
            db.query(Skill).filter(Skill.id == skill_id).delete()
            db.query(Skill).filter(Skill.id == low_skill_id).delete()
            db.commit()
