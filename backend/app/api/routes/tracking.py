
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.location import Location
from app.models.package import Package
from app.schemas.location import LocationRead
from app.services.geospatial_service import make_demo_coordinate

router = APIRouter()


@router.get("/{package_id}/locations", response_model=list[LocationRead])
def get_locations(package_id: int, db: Session = Depends(get_db)):
    package = db.get(Package, package_id)
    if package is None:
        raise HTTPException(status_code=404, detail="Package not found")
    return db.scalars(
        select(Location).where(Location.package_id == package_id)
        .order_by(Location.recorded_at.asc())
    ).all()


@router.post("/{package_id}/simulate", response_model=LocationRead, status_code=201)
def simulate_location(package_id: int, db: Session = Depends(get_db)):
    package = db.get(Package, package_id)
    if package is None:
        raise HTTPException(status_code=404, detail="Package not found")
    longitude, latitude = make_demo_coordinate()
    location = Location(
        package_id=package_id,
        longitude=longitude,
        latitude=latitude,
        recorded_at=datetime.now(timezone.utc),
    )
    db.add(location)
    package.status = "IN_TRANSIT"
    db.commit()
    db.refresh(location)
    return location
