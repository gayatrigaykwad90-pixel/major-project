from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

QUESTION_TYPES = {"multiple_choice", "true_false"}
DIFFICULTIES = {"easy", "medium", "hard"}


class AssessmentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    skill_id: int = Field(gt=0)
    career_id: int | None = Field(default=None, gt=0)
    classroom_id: int = Field(gt=0)
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    passing_score: float = Field(default=60.0, ge=0, le=100)
    fullscreen_required: bool = True
    tab_switch_monitoring: bool = True
    max_violations: int | None = Field(default=None, ge=1, le=100)

    @field_validator("title")
    @classmethod
    def trim_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("title cannot be blank")
        return value


class AssessmentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=4000)
    skill_id: int | None = Field(default=None, gt=0)
    career_id: int | None = Field(default=None, gt=0)
    classroom_id: int | None = Field(default=None, gt=0)
    duration_minutes: int | None = Field(default=None, ge=1, le=600)
    passing_score: float | None = Field(default=None, ge=0, le=100)
    fullscreen_required: bool | None = None
    tab_switch_monitoring: bool | None = None
    max_violations: int | None = Field(default=None, ge=1, le=100)

    @model_validator(mode="after")
    def at_least_one_field(self):
        if not any(
            getattr(self, name) is not None
            for name in (
                "title",
                "description",
                "skill_id",
                "career_id",
                "classroom_id",
                "duration_minutes",
                "passing_score",
                "fullscreen_required",
                "tab_switch_monitoring",
                "max_violations",
            )
        ):
            raise ValueError("provide at least one field to update")
        return self


class QuestionCreate(BaseModel):
    question_type: str = Field(default="multiple_choice")
    prompt: str = Field(min_length=1, max_length=2000)
    options: list[str] = Field(default_factory=list, max_length=6)
    correct_option: int = Field(ge=0, le=6)
    difficulty: str = Field(default="medium")
    marks: float = Field(default=1.0, gt=0, le=100)
    explanation: str | None = Field(default=None, max_length=2000)

    @field_validator("question_type")
    @classmethod
    def known_type(cls, value: str) -> str:
        if value not in QUESTION_TYPES:
            raise ValueError(f"question_type must be one of {sorted(QUESTION_TYPES)}")
        return value

    @field_validator("difficulty")
    @classmethod
    def known_difficulty(cls, value: str) -> str:
        if value not in DIFFICULTIES:
            raise ValueError(f"difficulty must be one of {sorted(DIFFICULTIES)}")
        return value

    @model_validator(mode="after")
    def validate_options(self):
        if self.question_type == "true_false":
            self.options = ["True", "False"]
            if self.correct_option not in (0, 1):
                raise ValueError("true/false questions need correct_option 0 or 1")
        else:
            cleaned = [option.strip() for option in self.options]
            if len(cleaned) < 2 or any(not option for option in cleaned):
                raise ValueError("multiple-choice questions need at least two non-blank options")
            if len(set(cleaned)) != len(cleaned):
                raise ValueError("options must be unique")
            if self.correct_option >= len(cleaned):
                raise ValueError("correct_option is out of range")
            self.options = cleaned
        return self


class AnswerSubmission(BaseModel):
    question_id: int = Field(gt=0)
    chosen_option: int = Field(ge=0, le=6)


class SubmitAttemptRequest(BaseModel):
    answers: list[AnswerSubmission] = Field(default_factory=list, max_length=200)


class SaveAnswersRequest(BaseModel):
    answers: list[AnswerSubmission] = Field(default_factory=list, max_length=200)


class OverrideRequest(BaseModel):
    override_percentage: float = Field(ge=0, le=100)
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def non_blank_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("reason must not be blank")
        return value


# --- Exam-mode proctoring -----------------------------------------------------
# Browsers can only *report* focus signals; the persisted event rows are the
# authoritative violation history. A student can never set, clear, or rewrite
# their count — the server derives it from stored rows at read time.

EVENT_TYPES = {"TAB_SWITCH", "WINDOW_BLUR", "FULLSCREEN_EXIT", "FOCUS_RETURN"}


class AttemptEventCreate(BaseModel):
    event_type: str
    detail: str | None = Field(default=None, max_length=255)

    @field_validator("event_type")
    @classmethod
    def known_event(cls, value: str) -> str:
        if value not in EVENT_TYPES:
            raise ValueError(f"event_type must be one of {sorted(EVENT_TYPES)}")
        return value

    @field_validator("detail")
    @classmethod
    def trim_detail(cls, value: str | None) -> str | None:
        value = (value or "").strip() or None
        return value[:255] if value else None


class AttemptEventRead(BaseModel):
    id: int
    attempt_id: int
    event_type: str
    occurred_at: datetime
    model_config = {"from_attributes": True}


class SkillCatalogueItem(BaseModel):
    id: int
    name: str
    category: str
    model_config = {"from_attributes": True}


class AttemptSummary(BaseModel):
    """Compact attempt history row — shared by student and teacher views."""

    attempt_id: int
    attempt_number: int
    status: str
    percentage: float
    passed: bool
    auto_submitted: bool
    submitted_at: datetime | None
    override_percentage: float | None = None
