"""In-process publish/subscribe for live updates (fed to browsers via Server-Sent Events).

Every connected browser gets its own queue. Publishing is safe from any thread, so sync
endpoints (which FastAPI runs in a thread pool) can publish as well as the async loop.
Single-process only: with several server workers you would need Redis or Postgres
LISTEN/NOTIFY instead.
"""

import asyncio
from dataclasses import dataclass
from typing import Any

QUEUE_SIZE = 256


@dataclass(frozen=True)
class Event:
    type: str  # "package", "location" or "simulation"
    data: Any


class EventBroker:
    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[Event]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self) -> asyncio.Queue[Event]:
        queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=QUEUE_SIZE)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[Event]) -> None:
        self._subscribers.discard(queue)

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)

    def publish(self, event: Event) -> None:
        if self._loop is None or self._loop.is_closed():
            return  # nobody can be listening (e.g. app not started)
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is self._loop:
            self._deliver(event)
        else:
            self._loop.call_soon_threadsafe(self._deliver, event)

    def _deliver(self, event: Event) -> None:
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                pass  # a stalled client misses updates; it resyncs on reconnect


broker = EventBroker()
