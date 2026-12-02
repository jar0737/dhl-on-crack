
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
python -m app.cli create-user <your-name>   # first time only: a dashboard account
uvicorn app.main:app --reload --timeout-graceful-shutdown 2
```
API: http://localhost:8000 | Swagger: http://localhost:8000/docs

## Start frontend (second terminal)
```bash
cd frontend
npm install
npm run dev
```
UI: http://localhost:5173 (staff dashboard, sign-in required) and http://localhost:5173/track (public tracking page, e.g. `/track/DEMO-001`)

## Accounts
The dashboard and its API need a signed-in staff account; the public tracking page does not.
From `backend/`:
```bash
python -m app.cli create-user alice     # asks for a password (min. 10 characters)
python -m app.cli set-password alice    # also signs alice out everywhere
python -m app.cli list-users
```
Passwords are hashed with Argon2. Sign-in sets an HttpOnly, SameSite=Lax session cookie;
only a SHA-256 hash of the session token is stored. Five failed sign-ins lock a username for
15 minutes. Behind HTTPS, set `SESSION_COOKIE_SECURE=true`.

## Endpoints
Public:
- `GET /health`
- `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
Staff only (session cookie):
- `GET /api/cities` — German cities a package can be sent between
- `GET /api/packages` — includes each package's planned route and progress
- `POST /api/packages`
- `GET /api/tracking/{package_id}/locations`
- `POST /api/tracking/{package_id}/simulate` — records the next GPS fix
- `GET /api/simulation`, `PUT /api/simulation` `{"running": true}` — auto-simulation state / start / pause
- `GET /api/events` — live updates as Server-Sent Events (`package`, `location`, `simulation`)
- `GET /api/packages/{id}/route` — the roads of each leg as coordinates

Public tracking:
- `GET /api/track/{tracking_number}` — tracking view (case-insensitive; no internal ids or descriptions)
- `GET /api/track/{tracking_number}/route` — the roads of each leg
- `GET /api/track/{tracking_number}/events` — live updates for that one package only

Example package:
```json
{"tracking_number":"DEMO-001","description":"Books","origin":"Kiel","destination":"München"}
```

## Route simulation
Packages travel hub-and-spoke: origin city → nearest sorting hub → hub nearest the
destination → destination city (`backend/app/services/routing_service.py`). When a package is
created, `journey_service.py` splits that into vehicle legs:

| Leg | Vehicle | Step per tick |
|---|---|---|
| origin → first hub | pickup van (e.g. `KI-PT 122`) | 8 km |
| hub → hub | linehaul truck (e.g. `HH-PT 6385`) | 25 km |
| last hub → destination | delivery van (e.g. `M-PT 247`) | 8 km |

Each leg's real road comes from the [OSRM](https://project-osrm.org) public demo server and is
stored in PostGIS (`route_legs.geometry`, a LINESTRING). Roads between the same two places are
fetched once and reused. Without OSRM (`OSRM_BASE_URL=""`, or the server is unreachable) a leg
falls back to a straight line. The demo server is for light use only; run your own OSRM for
anything bigger.

Every GPS fix lies exactly on the road. At each sorting centre a package goes through
Arrived → Sorted → Loaded onto the next vehicle → Departed, one step per tick. Statuses:
`CREATED → PICKED_UP → IN_TRANSIT ⇄ AT_HUB → OUT_FOR_DELIVERY → DELIVERED`.

**Auto-simulation:** "Start auto-simulation" in the UI moves every undelivered package one
step every second (`SIMULATION_INTERVAL_SECONDS`; set `SIMULATION_AUTOSTART=true` to start it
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
