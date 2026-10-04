from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class TeacherNoteCreate(BaseModel):
    note: str = Field(min_length=1, max_length=10000)
    skill_id: int | None = Field(default=None, gt=0)

    @field_validator("note")
    @classmethod
    def trim_note(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("note cannot be blank")
        return value


class TeacherNoteResponse(BaseModel):
    id: int
    teacher_id: int
    student_id: int
    skill_id: int | None
    note: str
    created_at: datetime
    model_config = {"from_attributes": True}
