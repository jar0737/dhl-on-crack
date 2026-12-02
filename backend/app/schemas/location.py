from datetime import datetime

from pydantic import BaseModel, ConfigDict


class LocationRead(BaseModel):
    id: int
    package_id: int
    longitude: float
    latitude: float
    label: str | None
    recorded_at: datetime
    model_config = ConfigDict(from_attributes=True)
