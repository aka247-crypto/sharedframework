"""Demonstrate logging observable state changes and event-bus events.

Run from the repository root with:
    PYTHONPATH=.. python examples/logging_hooks_example.py
"""

from pathlib import Path

from sharedframework import LoggingHooks, LoggingManager, ObservableDict
from sharedframework.events import EventBus


def main() -> None:
    bus = EventBus()
    manager = LoggingManager(
        workspace_root=Path(__file__).resolve().parent,
        event_bus=bus,
        config={
            "level": "DEBUG",
            "context": {"include_state_values": True},
            "sinks": {
                "console": {"enabled": True, "level": "DEBUG"},
                "file": {"enabled": False},
            },
        },
    )
    hooks = LoggingHooks(manager)
    state = ObservableDict({"count": 0})

    try:
        hooks.watch_state(state, key="count")
        hooks.watch_events(bus, "demo", include_payload=True)

        state["count"] += 1
        bus.emit("task.completed", {"count": state["count"]}, path="demo")
    finally:
        hooks.close()
        manager.close()


if __name__ == "__main__":
    main()
