"""Thread-safe event bus bridging LangGraph worker threads to async SSE streams."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass, field
import threading
from typing import Any


@dataclass
class TaskEventBus:
    """Manages per-task asyncio subscriber queues for Server-Sent Events."""

    _lock: threading.Lock = field(default_factory=threading.Lock)
    _subscribers: dict[str, list[tuple[asyncio.AbstractEventLoop, asyncio.Queue[dict[str, Any]]]]] = field(
        default_factory=lambda: defaultdict(list)
    )

    def subscribe(self, task_id: str) -> asyncio.Queue[dict[str, Any]]:
        """Register an async queue for the current event loop."""
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        with self._lock:
            self._subscribers[task_id].append((loop, queue))
        return queue

    def unsubscribe(self, task_id: str, queue: asyncio.Queue[dict[str, Any]]) -> None:
        """Remove a subscriber queue when the SSE client disconnects."""
        with self._lock:
            entries = self._subscribers.get(task_id, [])
            self._subscribers[task_id] = [(lp, q) for lp, q in entries if q is not queue]
            if not self._subscribers[task_id]:
                self._subscribers.pop(task_id, None)

    def publish(self, task_id: str, event_type: str, data: dict[str, Any]) -> None:
        """Publish an event from any thread to all async SSE subscribers."""
        payload = {"type": event_type, "data": data}
        with self._lock:
            targets = list(self._subscribers.get(task_id, []))
        for loop, queue in targets:
            if not loop.is_closed():
                loop.call_soon_threadsafe(queue.put_nowait, payload)


event_bus = TaskEventBus()
