from datetime import UTC, datetime

from geoalchemy2 import Geometry
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Location(Base):
    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("packages.id", ondelete="CASCADE"), index=True)
    # SRID 4326 represents longitude/latitude coordinates.
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    # Name of the hub or city when the fix was taken exactly there, e.g. "Hub Frankfurt".
    label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # What happened: PICKED_UP, IN_TRANSIT, OUT_FOR_DELIVERY, ARRIVED_FACILITY, SORTED, LOADED,
    # DEPARTED or DELIVERED. NULL for fixes recorded before handling events existed.
    kind: Mapped[str | None] = mapped_column(String(20), nullable=True)
    leg_seq: Mapped[int | None] = mapped_column(Integer, nullable=True)
    vehicle_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    point = mapped_column(Geometry(geometry_type="POINT", srid=4326), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), index=True
    )
    package = relationship("Package", back_populates="locations")
