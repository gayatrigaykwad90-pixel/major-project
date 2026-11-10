from pydantic import BaseModel, Field, model_validator


class SkillResponse(BaseModel):
    id: int
    name: str
    category: str
    aliases: list = []
    description: str | None = None
    model_config = {"from_attributes": True}

class SkillExtractionRequest(BaseModel):
    document_id: int | None = Field(default=None, gt=0)
    raw_text: str | None = Field(default=None, max_length=500000)
    @model_validator(mode="after")
    def exactly_one_source(self):
        if bool(self.document_id) == bool(self.raw_text and self.raw_text.strip()):
            raise ValueError("Provide exactly one of document_id or raw_text")
        return self

class SkillExtractionCandidate(BaseModel):
    skill_id: int
    skill_name: str
    matched_text: str
    confidence: float = Field(ge=0, le=1)
    match_type: str

class StudentSkillResponse(BaseModel):
    skill_id: int
    skill_name: str
    proficiency: float
    confidence: float
    status: str

class SkillEvidenceResponse(BaseModel):
    id: int
    source_table: str
    source_id: int
    strength: float

class StudentSkillDetail(StudentSkillResponse):
    evidence: list[SkillEvidenceResponse]

class SkillExtractionCommitRequest(BaseModel):
    document_id: int
    candidates: list[SkillExtractionCandidate] = Field(max_length=100)


class SkillClaimsRequest(BaseModel):
    skill_ids: list[int] = Field(min_length=1, max_length=100)
