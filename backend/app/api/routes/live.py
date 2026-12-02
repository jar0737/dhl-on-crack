from collections.abc import AsyncIterable

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel

from app.services import simulation_service
from app.services.events import Event, broker

router = APIRouter()


class SimulationUpdate(BaseModel):
    running: bool


@router.get("/simulation")
def get_simulation():
    return simulation_service.state.snapshot()


@router.put("/simulation")
def update_simulation(payload: SimulationUpdate):
    """Start or pause auto-simulation (moves every undelivered package one step per interval)."""
    return simulation_service.set_running(payload.running)


@router.get("/events", response_class=EventSourceResponse)
async def stream_events() -> AsyncIterable[ServerSentEvent]:
    """Live updates as Server-Sent Events: `package`, `location` and `simulation` events.

    Browsers use `new EventSource(url)`; it reconnects by itself after `retry` ms.
    """
    queue = broker.subscribe()
    try:
        # Tell a fresh (or reconnecting) client the current simulation state straight away.
        yield ServerSentEvent(event="simulation", data=simulation_service.state.snapshot(), retry=2000)
        while True:
            event: Event = await queue.get()
            yield ServerSentEvent(event=event.type, data=event.data)
    finally:
        broker.unsubscribe(queue)
