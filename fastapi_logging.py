"""Optional FastAPI adapter for browser log ingestion."""

from typing import Callable, Literal, Sequence

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from .logging_system import LoggingManager


class BrowserLog(BaseModel):
    kind: Literal["console", "error", "unhandledrejection", "vue_error"]
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    message: str = Field(max_length=4000)


def create_browser_log_router(
    manager: LoggingManager,
    *,
    dependencies: Sequence[Callable],
    path: str = "/api/client-logs",
) -> APIRouter:
    """Create an ingestion route; callers supply authentication/authorization dependencies."""
    router = APIRouter(dependencies=[Depends(dependency) for dependency in dependencies])

    @router.post(path, status_code=204)
    def receive_browser_log(entry: BrowserLog):
        manager.emit(
            event_name=f"browser.{entry.kind}",
            level=entry.level,
            message=entry.message,
            dispatcher="browser",
        )
        return Response(status_code=204)

    return router
