from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.package import Package
from app.schemas.package import PackageCreate, PackageRead
from app.services.events import Event, broker

router = APIRouter()


@router.get("", response_model=list[PackageRead])
def list_packages(db: Session = Depends(get_db)):
    return db.scalars(select(Package).order_by(Package.created_at.desc())).all()


@router.post("", response_model=PackageRead, status_code=status.HTTP_201_CREATED)
def create_package(payload: PackageCreate, db: Session = Depends(get_db)):
    existing = db.scalar(select(Package).where(Package.tracking_number == payload.tracking_number))
    if existing:
        raise HTTPException(status_code=409, detail="Tracking number already exists")
    new_package = Package(**payload.model_dump())
    db.add(new_package)
    db.commit()
    db.refresh(new_package)
    result = PackageRead.model_validate(new_package)
    broker.publish(Event("package", result))
    return result
