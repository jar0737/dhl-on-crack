"""What the public tracking page may see: no internal ids, no package description."""

from datetime import datetime

from pydantic import BaseModel

from app.schemas.package import Waypoint


class TrackingEvent(BaseModel):
    # PICKED_UP | IN_TRANSIT | OUT_FOR_DELIVERY | ARRIVED_FACILITY | SORTED | LOADED | DEPARTED | DELIVERED
    kind: str
    message: str
    vehicle: str | None  # e.g. "delivery van M-PT 311"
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
    current_vehicle: str | None  # e.g. "linehaul truck HH-PT 4821"; None before pickup/after delivery
    next_stop: str | None
    km_to_next_stop: float | None
    events: list[TrackingEvent]  # oldest first
