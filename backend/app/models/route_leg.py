from geoalchemy2 import Geometry
from sqlalchemy import Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class RouteLeg(Base):
    """One vehicle's part of a journey, e.g. Hub Hamburg -> Hub München on a linehaul truck.

    `geometry` is the road the vehicle drives (from OSRM), or a straight line as fallback.
    """

    __tablename__ = "route_legs"
    __table_args__ = (UniqueConstraint("package_id", "seq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    package_id: Mapped[int] = mapped_column(ForeignKey("packages.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)  # 0 = pickup leg
    from_name: Mapped[str] = mapped_column(String(80))
    to_name: Mapped[str] = mapped_column(String(80))
    vehicle_type: Mapped[str] = mapped_column(String(20))  # PICKUP_VAN | LINEHAUL_TRUCK | DELIVERY_VAN
    vehicle_id: Mapped[str] = mapped_column(String(20))  # e.g. "HH-PT 4821"
    length_km: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(10))  # "osrm" (real roads) | "straight" (fallback)
    geometry = mapped_column(Geometry(geometry_type="LINESTRING", srid=4326), nullable=False)
    package = relationship("Package", back_populates="legs")
