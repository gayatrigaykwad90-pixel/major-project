"""Request/response contracts for classroom enrollment requests."""

from pydantic import BaseModel, ConfigDict


class EnrollmentResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EnrollmentRequestCreate(EnrollmentResponseModel):
    classroom_id: int


class EnrollmentRequestItem(EnrollmentResponseModel):
    request_id: int
    classroom_id: int
    classroom_name: str
    status: str
    requested_at: str
    responded_at: str | None = None
    response_note: str | None = None


class PendingEnrollmentRequestItem(EnrollmentResponseModel):
    request_id: int
    student_id: int
    student_name: str
    student_email: str
    classroom_id: int
    classroom_name: str
    status: str
    requested_at: str


class EnrollmentRespondRequest(EnrollmentResponseModel):
    approve: bool
    note: str | None = None


class EnrollmentRequestResponse(EnrollmentResponseModel):
    request_id: int
    student_id: int
    classroom_id: int
    status: str
    requested_at: str
