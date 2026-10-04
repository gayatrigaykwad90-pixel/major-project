from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ProgressStatus = Literal["not_started", "in_progress", "completed", "paused"]


class ProgressCreate(BaseModel):
    resource_id: int = Field(gt=0)


class ProgressUpdate(BaseModel):
    status: ProgressStatus


class ProgressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    student_id: int
    resource_id: int | None = None
    status: ProgressStatus
    created_at: datetime
    updated_at: datetime
