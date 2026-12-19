from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class StudentCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    email: str = Field(min_length=5, max_length=255)
    external_id: str | None = Field(default=None, max_length=64)


class StudentResponse(BaseModel):
    id: int
    external_id: str | None = None
    username: str
    email: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)