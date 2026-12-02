from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.location import Location
from app.models.package import Package
from app.schemas.location import LocationRead
from app.schemas.package import SimulationResult
from app.services import simulation_service

router = APIRouter()


@router.get("/{package_id}/locations", response_model=list[LocationRead])
def get_locations(package_id: int, db: Session = Depends(get_db)):
    package = db.get(Package, package_id)
    if package is None:
        raise HTTPException(status_code=404, detail="Package not found")
    return db.scalars(
        select(Location).where(Location.package_id == package_id).order_by(Location.recorded_at.asc())
    ).all()


@router.post("/{package_id}/simulate", response_model=SimulationResult, status_code=201)
def simulate_location(package_id: int, db: Session = Depends(get_db)):
    """Record the package's next GPS fix: pickup at the origin, then ~50 km steps along its route."""
    package = db.get(Package, package_id, with_for_update=True)
    if package is None:
        raise HTTPException(status_code=404, detail="Package not found")
    try:
        location = simulation_service.advance_package(db, package)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    db.commit()
    result = simulation_service.to_result(db, package, location)
    simulation_service.publish_result(result)
    return result
