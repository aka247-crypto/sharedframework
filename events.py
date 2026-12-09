from __future__ import annotations

import asyncio
import inspect
import threading
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

from .pathing import PathEngine, PathLike
from .metadata import MetaTagEngine


@dataclass
class EventEnvelope:
    name: str
    payload: Dict[str, Any] = field(default_factory=dict)
    source: Any = None
    path: Tuple[str, ...] = ()
    timestamp: float = field(default_factory=lambda: __import__("time").time())
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    meta: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self):
        return {
            "name": self.name,
            "payload": self.payload,
            "source": repr(self.source) if self.source is not None else None,
            "path": list(self.path),
            "timestamp": self.timestamp,
            "id": self.id,
            "meta": self.meta,
        }


class EventBus:
    """Path-aware event bus with subscription, bubble, and filter support.

    This is the direct implementation of the observed event emitter patterns across the
    workspace, generalized into a reusable framework.
    """

    def __init__(self, path_engine: Optional[PathEngine] = None, meta_engine: Optional[MetaTagEngine] = None):
        self.path_engine = path_engine or PathEngine()
        self.meta_engine = meta_engine or MetaTagEngine(self.path_engine)
        self._subscribers: Dict[str, List[Callable]] = {}
        self._lock = threading.RLock()

    def subscribe(self, path: PathLike, callback: Callable, *, event_name: Optional[str] = None, predicate: Optional[Callable] = None):
        route_key = "/".join(self.path_engine.normalize(path)) or "*"
        data = {"callback": callback, "event_name": event_name, "predicate": predicate}
        with self._lock:
            self._subscribers.setdefault(route_key, []).append(data)
        return data

    def unsubscribe(self, path: PathLike, callback: Callable):
        route_key = "/".join(self.path_engine.normalize(path)) or "*"
        with self._lock:
            entries = self._subscribers.get(route_key, [])
            self._subscribers[route_key] = [entry for entry in entries if entry["callback"] is not callback]
            if not self._subscribers[route_key]:
                del self._subscribers[route_key]

    def emit(self, event_name: str, payload: Optional[Dict[str, Any]] = None, *, path: PathLike = (), source: Any = None, meta: Optional[Dict[str, Any]] = None):
        envelope = EventEnvelope(name=event_name, payload=payload or {}, source=source, path=tuple(self.path_engine.normalize(path)), meta=meta or {})
        self._dispatch(envelope)
        return envelope

    def _dispatch(self, envelope: EventEnvelope):
        route_candidates = self._candidate_routes(envelope.path)
        with self._lock:
            subscribers = []
            for route in route_candidates:
                subscribers.extend(self._subscribers.get(route, []))

        for entry in subscribers:
            callback = entry["callback"]
            if entry["event_name"] and entry["event_name"] != envelope.name:
                continue
            if entry["predicate"] and not entry["predicate"](envelope):
                continue
            if inspect.iscoroutinefunction(callback):
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(callback(envelope))
                except RuntimeError:
                    asyncio.run(callback(envelope))
            else:
                callback(envelope)

    def _candidate_routes(self, path: Tuple[str, ...]) -> List[str]:
        if not path:
            return ["*"]
        normalized = list(path)
        candidates = ["/".join(normalized), "/".join(normalized[:-1]), normalized[0] if normalized else "*"]
        return list(dict.fromkeys(item for item in candidates if item))

    def bubble(self, event_name: str, payload: Optional[Dict[str, Any]] = None, *, source: Any = None, path: PathLike = (), meta: Optional[Dict[str, Any]] = None):
        return self.emit(event_name, payload=payload, path=path, source=source, meta=meta)

    def attach_metadata(self, event: EventEnvelope, **metadata):
        event.meta.update(metadata)
        if self.meta_engine:
            self.meta_engine.tag(event, "event", source="event_bus", **metadata)
        return event


__all__ = ["EventEnvelope", "EventBus"]
