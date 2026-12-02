# Import every model so SQLAlchemy relationships resolve and Alembic sees all tables.
from app.models import location, package, route_leg, user  # noqa: F401
