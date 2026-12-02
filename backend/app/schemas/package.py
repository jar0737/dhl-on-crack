from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

from app.schemas.location import LocationRead
from app.services.routing_service import CITIES, plan_route, route_length_km


class PackageCreate(BaseModel):
    tracking_number: str = Field(min_length=3, max_length=80)
    description: str | None = Field(default=None, max_length=255)
    origin: str
    destination: str

    @model_validator(mode="after")
    def check_cities(self):
        for field in ("origin", "destination"):
            if getattr(self, field) not in CITIES:
                raise ValueError(f"Unknown {field} city: {getattr(self, field)}")
        if self.origin == self.destination:
            raise ValueError("Origin and destination must differ")
        return self


class Waypoint(BaseModel):
    name: str
    latitude: float
    longitude: float
    is_hub: bool


class LegRead(BaseModel):
    seq: int
    from_name: str
    to_name: str
    vehicle_type: str
    vehicle_id: str
    length_km: float
    source: str  # "osrm" = real roads, "straight" = fallback
    model_config = ConfigDict(from_attributes=True)


class LegGeometry(LegRead):
    coordinates: list[tuple[float, float]]  # [lat, lng] along the road


class PackageRead(BaseModel):
    id: int
    tracking_number: str
    description: str | None
    origin: str
    destination: str
    status: str
    stage: str
    current_leg: int
    leg_progress_km: float
    route_progress_km: float
    legs: list[LegRead]
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

    @computed_field
    @property
    def planned_route(self) -> list[Waypoint]:
        return [
            Waypoint(name=w.name, latitude=w.lat, longitude=w.lng, is_hub=w.is_hub)
            for w in plan_route(self.origin, self.destination)
        ]

    @computed_field
    @property
    def route_length_km(self) -> float:
        if self.legs:  # real road distance
            return round(sum(leg.length_km for leg in self.legs), 1)
        return round(route_length_km(plan_route(self.origin, self.destination)), 1)


class SimulationResult(BaseModel):
    package: PackageRead
    location: LocationRead
