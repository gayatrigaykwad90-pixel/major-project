"""Classroom enrollment request service."""

from sqlalchemy import func, select

from app.core.exceptions import forbidden, not_found
from app.models.classroom import Classroom
from app.models.enrollment import EnrollmentRequest
from app.models.student import StudentProfile
from app.models.user import User


def list_pending_requests(db, teacher_id: int) -> list[dict]:
    rows = db.execute(
        select(
            EnrollmentRequest, StudentProfile, User, Classroom,
        )
        .join(StudentProfile, StudentProfile.id == EnrollmentRequest.student_id)
        .join(User, User.id == StudentProfile.user_id)
        .join(Classroom, Classroom.id == EnrollmentRequest.classroom_id)
        .where(EnrollmentRequest.status == "pending", Classroom.teacher_user_id == teacher_id)
        .order_by(EnrollmentRequest.requested_at.asc())
    ).all()
    return [
        {
            "request_id": req.id,
            "student_id": profile.id,
            "student_name": user.full_name,
            "student_email": user.email,
            "classroom_id": classroom.id,
            "classroom_name": classroom.name,
            "status": req.status,
            "requested_at": req.requested_at.isoformat(),
        }
        for req, profile, user, classroom in rows
    ]


def respond_to_request(db, request_id: int, teacher_id: int, approve: bool, note: str | None = None) -> EnrollmentRequest:
    req = db.get(EnrollmentRequest, request_id)
    if req is None:
        raise not_found("Enrollment request")
    classroom = db.get(Classroom, req.classroom_id)
    if classroom is None or classroom.teacher_user_id != teacher_id:
        raise forbidden()
    if req.status != "pending":
        raise forbidden()
    req.status = "approved" if approve else "rejected"
    req.responded_at = func.now()
    req.responded_by = teacher_id
    req.response_note = note
    if approve:
        profile = db.get(StudentProfile, req.student_id)
        if profile is not None:
            profile.classroom_id = classroom.id
    db.commit()
    db.refresh(req)
    return req


def request_enrollment(db, student_id: int, classroom_id: int) -> EnrollmentRequest:
    classroom = db.get(Classroom, classroom_id)
    if classroom is None:
        raise not_found("Classroom")
    student = db.get(StudentProfile, student_id)
    if student is None:
        raise not_found("Student")
    existing = db.scalar(
        select(EnrollmentRequest).where(
            EnrollmentRequest.student_id == student_id,
            EnrollmentRequest.classroom_id == classroom_id,
        )
    )
    if existing is not None:
        return existing
    entry = EnrollmentRequest(student_id=student_id, classroom_id=classroom_id, status="pending")
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def list_all_requests(db) -> list[dict]:
    rows = db.execute(
        select(EnrollmentRequest, StudentProfile, User, Classroom)
        .join(StudentProfile, StudentProfile.id == EnrollmentRequest.student_id)
        .join(User, User.id == StudentProfile.user_id)
        .join(Classroom, Classroom.id == EnrollmentRequest.classroom_id)
        .order_by(EnrollmentRequest.requested_at.desc())
    ).all()
    return [
        {
            "request_id": req.id,
            "student_id": profile.id,
            "student_name": user.full_name,
            "classroom_id": classroom.id,
            "classroom_name": classroom.name,
            "status": req.status,
            "student_email": user.email,
            "requested_at": req.requested_at.isoformat(),
        }
        for req, profile, user, classroom in rows
    ]


def list_student_requests(db, student_id: int) -> list[dict]:
    rows = db.execute(
        select(EnrollmentRequest, Classroom)
        .join(Classroom, Classroom.id == EnrollmentRequest.classroom_id)
        .where(EnrollmentRequest.student_id == student_id)
        .order_by(EnrollmentRequest.requested_at.desc())
    ).all()
    return [
        {
            "request_id": req.id,
            "classroom_id": classroom.id,
            "classroom_name": classroom.name,
            "status": req.status,
            "requested_at": req.requested_at.isoformat(),
        }
        for req, classroom in rows
    ]


def list_classrooms(db, student_id: int) -> list[dict]:
    """Real classroom catalog; career relevance is not modeled, so expose all."""
    profile = db.get(StudentProfile, student_id)
    rows = db.execute(select(Classroom, User.full_name).join(
        User, User.id == Classroom.teacher_user_id).order_by(Classroom.name)).all()
    requests = {row.classroom_id: row for row in db.scalars(select(EnrollmentRequest).where(
        EnrollmentRequest.student_id == student_id))}
    return [{"classroom_id": room.id, "name": room.name, "teacher_name": teacher,
             "status": requests[room.id].status if room.id in requests else None,
             "is_current": bool(profile and profile.classroom_id == room.id)}
            for room, teacher in rows]


def count_pending_requests(db) -> int:
    return db.scalar(
        select(func.count(EnrollmentRequest.id)).where(EnrollmentRequest.status == "pending")
    ) or 0


def is_enrolled(db, student_id: int, classroom_id: int) -> bool:
    profile = db.get(StudentProfile, student_id)
    if profile is None:
        return False
    if profile.classroom_id != classroom_id:
        return False
    req = db.scalar(
        select(EnrollmentRequest).where(
            EnrollmentRequest.student_id == student_id,
            EnrollmentRequest.classroom_id == classroom_id,
            EnrollmentRequest.status == "approved",
        )
    )
    return req is not None
