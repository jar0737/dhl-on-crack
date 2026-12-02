
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class PackageCreate(BaseModel):
    tracking_number: str = Field(min_length=3, max_length=80)
    description: str | None = Field(default=None, max_length=255)
    status: str = "CREATED"


class PackageRead(BaseModel):
    id: int
    tracking_number: str
    description: str | None
    status: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
