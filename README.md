
# Package Tracker

Learning project: React + FastAPI + PostgreSQL/PostGIS with simulated GPS updates.

## Requirements
- Python 3.11+
- Node.js 20+
- Docker Desktop / Docker Engine with Compose

## Start PostGIS
From the project root:
```bash
docker compose up -d db
```
Database: localhost:5432, database `package_tracker`, user `tracker_user`.
These are local development credentials only.

## Start backend
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --timeout-graceful-shutdown 2
```
API: http://localhost:8000 | Swagger: http://localhost:8000/docs

## Start frontend (second terminal)
```bash
cd frontend
npm install
npm run dev
```
UI: http://localhost:5173 (dashboard) and http://localhost:5173/track (public tracking page, e.g. `/track/DEMO-001`)

## Starter endpoints
- `GET /health`
- `GET /api/cities` — German cities a package can be sent between
- `GET /api/packages` — includes each package's planned route and progress
- `POST /api/packages`
- `GET /api/tracking/{package_id}/locations`
- `POST /api/tracking/{package_id}/simulate` — records the next GPS fix
- `GET /api/simulation`, `PUT /api/simulation` `{"running": true}` — auto-simulation state / start / pause
- `GET /api/events` — live updates as Server-Sent Events (`package`, `location`, `simulation`)
- `GET /api/track/{tracking_number}` — public tracking view (case-insensitive; no internal ids or descriptions)
- `GET /api/track/{tracking_number}/events` — live updates for that one package only

Example package:
```json
{"tracking_number":"DEMO-001","description":"Books","origin":"Kiel","destination":"München"}
```

## Route simulation
Packages travel hub-and-spoke: origin city → nearest sorting hub → hub nearest the
destination → destination city (`backend/app/services/routing_service.py`).
Each simulate call moves the package up to 50 km along that path and stops exactly at
every hub. Status goes `CREATED → PICKED_UP → IN_TRANSIT / AT_HUB → DELIVERED`.
Legs are straight lines between waypoints, not real roads.

**Auto-simulation:** "Start auto-simulation" in the UI moves every undelivered package one
step every 2 seconds (`SIMULATION_INTERVAL_SECONDS`; set `SIMULATION_AUTOSTART=true` to start it
with the server). Every change is pushed to all open browser tabs over `/api/events`, so the
map updates live. The broker is in-process: run a single uvicorn worker.

`--timeout-graceful-shutdown 2` matters: without it uvicorn waits for open live streams to
close before restarting, so `--reload` appears to hang.

## Architecture / learning roadmap
- `frontend/`: React single-page application (Vite).
- `backend/app/api/`: HTTP routes; keep request/response handling here.
- `backend/app/schemas/`: Pydantic validation and API representations.
- `backend/app/models/`: SQLAlchemy database entities; `Location` has a PostGIS POINT.
- `backend/app/services/`: business logic, including route planning and GPS simulation.
- `backend/app/core/`: configuration and database session setup.
- `database/`: database initialization SQL.
- `docker-compose.yml`: reproducible local PostGIS service.

## Linting and formatting (Ruff)
From `backend/`, before committing:
```bash
ruff check . --fix   # lint and auto-fix safe issues
ruff format .        # format code
```
CI fails if either reports a problem. Settings live in `backend/ruff.toml`.

## Database migrations (Alembic)
The schema is managed by Alembic (`backend/migrations/`); the app never creates tables itself.
Run these from `backend/`:
```bash
alembic upgrade head                               # apply all migrations
alembic revision --autogenerate -m "add weight"    # after changing a model in app/models/
alembic downgrade -1                               # undo the last migration
alembic current                                    # show the database's revision
```
Always read a generated migration before applying it: autogenerate cannot detect
column renames (it sees a drop + add, which loses data) and needs help with server defaults.
CI runs `alembic check`, which fails if a model changed without a migration.

Tests use their own database, `package_tracker_test` (created and migrated automatically),
so running them never touches your dev data.

Next: road-following routes and authentication.
