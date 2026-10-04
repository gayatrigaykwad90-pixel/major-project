from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_role
from app.models.user import User
from app.schemas.teacher import TeacherNoteCreate, TeacherNoteResponse
from app.services.teacher_service import (
    create_note,
    list_classrooms,
    list_notes,
    list_students,
    student_detail,
)

router = APIRouter(prefix="/teacher", tags=["teacher"])


@router.get("/students")
def teacher_students(db: Session = Depends(get_db), teacher: User = Depends(require_role("teacher"))):
    return list_students(db, teacher.id)


@router.get("/classrooms")
def teacher_classrooms(db: Session = Depends(get_db), teacher: User = Depends(require_role("teacher"))):
    """Classrooms assigned to this teacher; identity and scope come from the session."""
    return list_classrooms(db, teacher.id)


@router.get("/students/{student_id}")
def teacher_student(student_id: int, db: Session = Depends(get_db), teacher: User = Depends(require_role("teacher"))):
    return student_detail(db, teacher.id, student_id)


@router.post("/students/{student_id}/notes", response_model=TeacherNoteResponse, status_code=201)
def add_note(student_id: int, payload: TeacherNoteCreate, db: Session = Depends(get_db),
             teacher: User = Depends(require_role("teacher"))):
    return create_note(db, teacher.id, student_id, payload.note, payload.skill_id)


@router.get("/students/{student_id}/notes", response_model=list[TeacherNoteResponse])
def student_notes(student_id: int, db: Session = Depends(get_db), teacher: User = Depends(require_role("teacher"))):
    return list_notes(db, teacher.id, student_id)
