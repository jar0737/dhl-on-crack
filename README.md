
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
uvicorn app.main:app --reload
```
API: http://localhost:8000 | Swagger: http://localhost:8000/docs

## Start frontend (second terminal)
```bash
cd frontend
npm install
npm run dev
```
UI: http://localhost:5173

## Starter endpoints
- `GET /health`
- `GET /api/cities` — German cities a package can be sent between
- `GET /api/packages` — includes each package's planned route and progress
- `POST /api/packages`
- `GET /api/tracking/{package_id}/locations`
- `POST /api/tracking/{package_id}/simulate` — records the next GPS fix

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

## Architecture / learning roadmap
- `frontend/`: React single-page application (Vite).
- `backend/app/api/`: HTTP routes; keep request/response handling here.
- `backend/app/schemas/`: Pydantic validation and API representations.
- `backend/app/models/`: SQLAlchemy database entities; `Location` has a PostGIS POINT.
- `backend/app/services/`: business logic, including route planning and GPS simulation.
- `backend/app/core/`: configuration and database session setup.
- `database/`: database initialization SQL.
- `docker-compose.yml`: reproducible local PostGIS service.

Next: introduce Alembic migrations, road-following routes, and authentication. The current backend creates tables on startup for simplicity and cannot alter existing tables: after a model change, drop the tables (`DROP TABLE locations, packages;`) and restart the backend. Migrations will replace this as the schema evolves.
