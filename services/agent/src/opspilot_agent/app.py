import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal, cast

from fastapi import Depends, FastAPI, HTTPException, Request, status
from pydantic import BaseModel

from opspilot_agent.config import Settings, get_settings
from opspilot_agent.db import Database, DatabaseUnavailableError

logger = logging.getLogger(__name__)


class HealthStatus(BaseModel):
    status: Literal["ok"]
    db: Literal["up"]


def get_db(request: Request) -> Database:
    return cast(Database, request.app.state.db)


def create_app(settings: Settings | None = None) -> FastAPI:
    """App factory: no I/O or env reads at import time (run with uvicorn --factory)."""
    resolved = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db = Database.from_settings(resolved)
        await db.open()
        app.state.db = db
        try:
            yield
        finally:
            await db.close()

    app = FastAPI(title="OpsPilot Agent", lifespan=lifespan)

    @app.get("/health")
    async def health(db: Annotated[Database, Depends(get_db)]) -> HealthStatus:
        try:
            await db.ping()
        except DatabaseUnavailableError as exc:
            logger.warning("database check failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"status": "error", "db": "down"},
            ) from exc
        return HealthStatus(status="ok", db="up")

    return app
