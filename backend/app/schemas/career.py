from pydantic import BaseModel


class CareerResponse(BaseModel):
    id: int
    name: str
    description: str | None = None
    model_config = {"from_attributes": True}
