from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class TaskSpec(BaseModel):
    raw_query: str
    domain: str | None = None
    object_type: str | None = None
    target_entity: str | None = None
    operation: str | None = None
    metric_intent: str | None = None
    time_scope: str | None = None
    filters: dict[str, Any] = Field(default_factory=dict)
    required_slots: list[str] = Field(default_factory=list)
    extracted_slots: dict[str, Any] = Field(default_factory=dict)
    confidence: float = 0.0
    unsupported_reason: str | None = None
