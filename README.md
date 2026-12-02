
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
- `GET /api/packages`
- `POST /api/packages`
- `GET /api/tracking/{package_id}/locations`
- `POST /api/tracking/{package_id}/simulate`

Example package:
```json
{"tracking_number":"DEMO-001","description":"Demo parcel","status":"CREATED"}
```

## Architecture / learning roadmap
- `frontend/`: React single-page application (Vite).
- `backend/app/api/`: HTTP routes; keep request/response handling here.
- `backend/app/schemas/`: Pydantic validation and API representations.
- `backend/app/models/`: SQLAlchemy database entities; `Location` has a PostGIS POINT.
- `backend/app/services/`: business logic, including simulated coordinate generation.
- `backend/app/core/`: configuration and database session setup.
- `database/`: database initialization SQL.
- `docker-compose.yml`: reproducible local PostGIS service.

Next: introduce Alembic migrations, route-based GPS simulation, Leaflet map rendering, tests, and authentication. The current backend creates tables on startup for simplicity; that will be replaced by migrations as the schema evolves.
