from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.package import Package
from app.schemas.package import LegGeometry, PackageCreate, PackageRead
from app.services import journey_service
from app.services.events import Event, broker

router = APIRouter()


@router.get("", response_model=list[PackageRead])
def list_packages(db: Session = Depends(get_db)):
    return db.scalars(
        select(Package).options(selectinload(Package.legs)).order_by(Package.created_at.desc())
    ).all()


@router.post("", response_model=PackageRead, status_code=status.HTTP_201_CREATED)
def create_package(payload: PackageCreate, db: Session = Depends(get_db)):
    """Creates the package and plans its journey: vehicles per leg and their real roads (OSRM)."""
    existing = db.scalar(select(Package).where(Package.tracking_number == payload.tracking_number))
    if existing:
        raise HTTPException(status_code=409, detail="Tracking number already exists")
    new_package = Package(**payload.model_dump())
    db.add(new_package)
    db.flush()
    journey_service.plan_journey(db, new_package)
    db.commit()
    db.refresh(new_package)
    result = PackageRead.model_validate(new_package)
    broker.publish(Event("package", result))
    return result


@router.get("/{package_id}/route", response_model=list[LegGeometry])
def package_route(package_id: int, db: Session = Depends(get_db)):
    """The roads the package drives, leg by leg."""
    package = db.get(Package, package_id)
    if package is None:
        raise HTTPException(status_code=404, detail="Package not found")
    if not package.legs and package.status != "DELIVERED":
        journey_service.plan_journey(db, package)  # packages created before road journeys existed
        db.commit()
    return journey_service.legs_with_geometry(db, package_id)
