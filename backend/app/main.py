
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import cities, packages, tracking
from app.core.config import settings
from app.core.database import Base, engine
from app.models import location, package  # noqa: F401 - register models


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Convenience for this first skeleton; later use Alembic migrations.
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Package Tracker API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(cities.router, prefix="/api/cities", tags=["cities"])
app.include_router(packages.router, prefix="/api/packages", tags=["packages"])
app.include_router(tracking.router, prefix="/api/tracking", tags=["tracking"])


@app.get("/health", tags=["system"])
def health_check():
    return {"status": "ok"}
