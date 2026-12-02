import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.database import SessionLocal
from app.main import app
from app.models.package import Package
from app.services import simulation_service
from app.services.events import Event, EventBroker


@pytest.fixture
def packages():
    """Two fresh packages; the test database is emptied of other packages first."""
    with SessionLocal() as db:
        db.query(Package).delete()
        created = [
            Package(tracking_number=f"AUTO-{uuid.uuid4().hex[:8]}", origin=o, destination=d)
            for o, d in [("Köln", "Bonn"), ("Kiel", "München")]
        ]
        db.add_all(created)
        db.commit()
        ids = [p.id for p in created]
    yield ids
    with SessionLocal() as db:
        db.query(Package).filter(Package.id.in_(ids)).delete()
        db.commit()


def test_tick_moves_every_undelivered_package(packages):
    results = simulation_service.run_tick()
    assert sorted(r.package.id for r in results) == sorted(packages)
    assert {r.package.status for r in results} == {"PICKED_UP"}


def test_tick_skips_delivered_packages(packages):
    for _ in range(30):  # Köln -> Bonn is short; Kiel -> München is not
        simulation_service.run_tick()
    with SessionLocal() as db:
        short = db.get(Package, packages[0])
        assert short.status == "DELIVERED"
        location_count = len(short.locations)
    simulation_service.run_tick()
    with SessionLocal() as db:
        assert len(db.get(Package, packages[0]).locations) == location_count


def test_simulation_can_be_started_and_paused():
    with TestClient(app) as client:
        assert client.get("/api/simulation").json()["running"] is False
        assert client.put("/api/simulation", json={"running": True}).json()["running"] is True
        assert client.put("/api/simulation", json={"running": False}).json()["running"] is False


def test_broker_delivers_to_every_subscriber_from_any_thread():
    async def scenario():
        broker = EventBroker()
        broker.bind(asyncio.get_running_loop())
        a, b = broker.subscribe(), broker.subscribe()
        broker.publish(Event("simulation", {"running": True}))  # same thread
        await asyncio.to_thread(broker.publish, Event("package", {"id": 1}))  # worker thread
        received = [(await q.get(), await q.get()) for q in (a, b)]
        broker.unsubscribe(a)
        broker.publish(Event("package", {"id": 2}))
        await asyncio.sleep(0)
        return received, a.qsize(), b.qsize()

    received, a_left, b_left = asyncio.run(scenario())
    for first, second in received:
        assert (first.type, second.type) == ("simulation", "package")
    assert (a_left, b_left) == (0, 1)
