"""Local-only FastAPI logging demonstration.

Run from the repository root (Linux/macOS):
    PYTHONPATH=.. uvicorn examples.logging_example:create_app --factory --host 127.0.0.1

On PowerShell, first set $env:PYTHONPATH = "..", then run:
    uvicorn examples.logging_example:create_app --factory --host 127.0.0.1

Install fastapi and uvicorn first. This example deliberately uses only a
loopback check for browser-log ingestion; use real authentication, CSRF
protection, request-size limits, and rate limiting in a deployed application.
Output is written to examples/logs/YYYY_MM_DD_example.log.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request

from sharedframework import LoggingHooks, LoggingManager, ObservableDict
from sharedframework.events import EventBus
from sharedframework.fastapi_logging import create_browser_log_router


def create_app(*, workspace_root: Path | None = None):
    # Construct one manager per worker, after any process fork.
    bus = EventBus()
    logs = LoggingManager(
        workspace_root=workspace_root or Path(__file__).resolve().parent,
        event_bus=bus,
        config={
            "level": "DEBUG",
            "sinks": {
                "console": {"enabled": False},
                "file": {"enabled": True, "level": "DEBUG", "path": "logs/example.log"},
            },
        },
    )
    hooks = LoggingHooks(logs)
    state = ObservableDict()
    hooks.watch_state(state, key="count")
    hooks.watch_events(bus, "demo")

    @hooks.call(event_name="demo.increment")
    def increment(value: int) -> int:
        return value + 1

    @asynccontextmanager
    async def lifespan(app):
        # Captures root Python logging and Uvicorn/access logs. Existing
        # handlers are restored on close; other custom handlers are removed
        # temporarily, so choose logger_names/replace_handlers for your app.
        logs.capture_python_logging(replace_handlers=True)
        # stderr includes uncaught tracebacks. Set stdout=True to also capture
        # print() calls; avoid doing so if stdout may contain sensitive data.
        logs.capture_standard_streams(stdout=False, stderr=True)
        logs.emit(event_name="demo.started", message="Example started")
        try:
            yield
        finally:
            # Stop producers and detach listeners before draining the writer.
            hooks.close()
            await asyncio.to_thread(logs.close)

    app = FastAPI(lifespan=lifespan)

    async def local_only(request: Request):
        if not request.client or request.client.host not in ("127.0.0.1", "::1"):
            raise HTTPException(status_code=403, detail="Local example only")

    # Replace local_only with the application's authentication dependencies.
    app.include_router(create_browser_log_router(logs, dependencies=[local_only]))

    @app.get("/api/demo")
    def demo():
        count = increment(state.get("count", 0))
        state["count"] = count
        bus.emit("incremented", {"count": count}, path="demo")
        logging.getLogger("example").info("Counter incremented to %d", count)
        return {"count": count}

    @app.get("/api/demo-error")
    def demo_error():
        # Uvicorn logs unhandled exceptions; stderr capture catches tracebacks
        # written directly to the standard error stream.
        raise RuntimeError("Example backend failure")

    return app
