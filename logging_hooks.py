"""Convenient, removable logging hooks for framework state and events."""

from typing import Any, Callable, List, Optional

from .logging_system import LoggingManager


class LoggingHooks:
    def __init__(self, manager: LoggingManager):
        self.manager = manager
        self._subscriptions: List[Callable[[], None]] = []

    def call(self, func: Optional[Callable] = None, **options: Any):
        """Return the manager's synchronous/asynchronous call decorator."""
        return self.manager.log_call(func, **options)

    def watch_state(
        self,
        state: Any,
        *,
        event_type: Optional[str] = None,
        key: Any = None,
        bubbles: bool = True,
    ) -> Callable[[], None]:
        listener = state.add_listener(
            self.manager.log_state_change, event_type=event_type, key=key, bubbles=bubbles
        )

        def unsubscribe():
            state.remove_listener(listener)
            if unsubscribe in self._subscriptions:
                self._subscriptions.remove(unsubscribe)

        self._subscriptions.append(unsubscribe)
        return unsubscribe

    def watch_events(
        self,
        bus: Any,
        path: Any,
        *,
        event_name: Optional[str] = None,
        include_payload: bool = False,
        level: str = "INFO",
    ) -> Callable[[], None]:
        def log_event(event):
            if event.name == "log_record" and event.source == "logging_system":
                return
            data = {"path": list(event.path), "event_id": event.id}
            if include_payload:
                data["payload"] = event.payload
            self.manager.emit(
                event_name=f"event.{event.name}",
                level=level,
                message="Event dispatched",
                dispatcher="event_bus",
                data=data,
            )

        bus.subscribe(path, log_event, event_name=event_name)

        def unsubscribe():
            bus.unsubscribe(path, log_event)
            if unsubscribe in self._subscriptions:
                self._subscriptions.remove(unsubscribe)

        self._subscriptions.append(unsubscribe)
        return unsubscribe

    def close(self):
        for unsubscribe in list(self._subscriptions):
            unsubscribe()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, exc_traceback):
        self.close()
