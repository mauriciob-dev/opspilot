from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class Incident(BaseModel):
    """Normalized incident, independent of which AWS service raised it."""

    dedupe_key: str
    source: Literal["cloudwatch_alarm", "ecs_task_stopped"]
    title: str
    status: Literal["firing", "resolved"]
    occurred_at: datetime
    summary: str
    resource: dict[str, str] = Field(default_factory=dict)
    raw: dict[str, Any] = Field(repr=False)