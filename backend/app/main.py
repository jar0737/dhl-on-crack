import asyncio
import contextlib
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.deps import require_user
from app.api.routes import auth, cities, live, packages, public_tracking, tracking
from app.core.config import settings
from app.services.events import broker
from app.services.simulation_service import simulation_loop


@asynccontextmanager
async def lifespan(app: FastAPI):
    broker.bind(asyncio.get_running_loop())
    task = asyncio.create_task(simulation_loop())
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task


# The database schema is managed by Alembic: run `alembic upgrade head` before starting.
app = FastAPI(title="Package Tracker API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Public: sign-in and the customer tracking page.
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(public_tracking.router, prefix="/api/track", tags=["public tracking"])

# Dashboard: every endpoint requires a signed-in staff member.
signed_in = [Depends(require_user)]
app.include_router(cities.router, prefix="/api/cities", tags=["cities"], dependencies=signed_in)
app.include_router(packages.router, prefix="/api/packages", tags=["packages"], dependencies=signed_in)
app.include_router(tracking.router, prefix="/api/tracking", tags=["tracking"], dependencies=signed_in)
app.include_router(live.router, prefix="/api", tags=["live"], dependencies=signed_in)


@app.get("/health", tags=["system"])
def health_check():
    return {"status": "ok"}
