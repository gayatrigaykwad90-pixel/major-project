from datetime import date

from pydantic import BaseModel, Field, model_validator


class ProfileUpdate(BaseModel):
    university: str | None = Field(None, max_length=255)
    degree: str | None = Field(None, max_length=255)
    graduation_year: int | None = Field(None, ge=1950, le=2100)
    target_career_id: int | None = Field(None, gt=0)

class ProfileResponse(ProfileUpdate):
    id: int
    user_id: int
    profile_completion_pct: int
    has_education: bool
    has_project: bool
    has_skills: bool
    has_target_career: bool
    onboarding_complete: bool
    model_config = {"from_attributes": True}

class DateRange(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    @model_validator(mode="after")
    def validate_date_range(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self

class EducationCreate(DateRange):
    institution: str = Field(min_length=1, max_length=255)
    degree: str | None = Field(None, max_length=255)
class EducationRead(EducationCreate):
    id: int
    model_config = {"from_attributes": True}

class ProjectCreate(DateRange):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(None, max_length=10000)
    url: str | None = Field(None, max_length=1024)
class ProjectRead(ProjectCreate):
    id: int
    model_config = {"from_attributes": True}

class CertificationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    issuer: str | None = Field(None, max_length=255)
    issued_date: date | None = None
    expiry_date: date | None = None
    @model_validator(mode="after")
    def validate_expiry(self):
        if self.issued_date and self.expiry_date and self.expiry_date < self.issued_date:
            raise ValueError("expiry_date must be on or after issued_date")
        return self
class CertificationRead(CertificationCreate):
    id: int
    model_config = {"from_attributes": True}

class InternshipCreate(DateRange):
    company: str = Field(min_length=1, max_length=255)
    role: str | None = Field(None, max_length=255)
class InternshipRead(InternshipCreate):
    id: int
    model_config = {"from_attributes": True}
