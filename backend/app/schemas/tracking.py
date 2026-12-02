"""What the public tracking page may see: no internal ids, no package description."""

from datetime import datetime

from pydantic import BaseModel

from app.schemas.package import Waypoint


class TrackingEvent(BaseModel):
    kind: str  # PICKED_UP | IN_TRANSIT | AT_HUB | DELIVERED
    message: str
    latitude: float
    longitude: float
    recorded_at: datetime


class PublicTracking(BaseModel):
    tracking_number: str
    status: str
    origin: str
    destination: str
    route_progress_km: float
    route_length_km: float
    planned_route: list[Waypoint]
    events: list[TrackingEvent]  # oldest first
