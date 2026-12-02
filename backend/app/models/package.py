from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Package(Base):
    __tablename__ = "packages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    tracking_number: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    origin: Mapped[str] = mapped_column(String(80), nullable=False)
    destination: Mapped[str] = mapped_column(String(80), nullable=False)
    # Kilometres travelled along the whole journey (all legs).
    route_progress_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="CREATED", nullable=False)
    # Fine-grained journey state (see services/simulation_service.py):
    # AWAITING_PICKUP -> DRIVING -> ARRIVED -> SORTED -> LOADED -> DRIVING ... -> DONE
    stage: Mapped[str] = mapped_column(String(20), default="AWAITING_PICKUP", nullable=False)
    current_leg: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    leg_progress_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    locations = relationship("Location", back_populates="package", cascade="all, delete-orphan")
    legs = relationship(
        "RouteLeg", back_populates="package", cascade="all, delete-orphan", order_by="RouteLeg.seq"
    )
