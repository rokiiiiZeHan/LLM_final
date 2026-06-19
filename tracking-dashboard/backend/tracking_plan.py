from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class TrackingPlanSource(BaseModel):
    source_type: str | None = None
    connector: str | None = None
    url: str | None = None
    source_config: dict[str, Any] = Field(default_factory=dict)
    access_method: str = "unknown"
    requires_login: bool = False


class TrackingPlanExtraction(BaseModel):
    target_metric: str | None = None
    metric_type: str | None = None
    fields: list[str] = Field(default_factory=list)
    needs_field_discovery: bool = False
    candidate_labels: list[str] = Field(default_factory=list)


class TrackingPlanSchedule(BaseModel):
    cadence: str | None = None
    timezone: str | None = None


class TrackingPlanView(BaseModel):
    preferred_view: str | None = None
    expected_data_kind: str | None = None
    expected_view_type: str | None = None


class TrackingPlanSafety(BaseModel):
    allow_arbitrary_code: bool = False
    allow_login_required_pages: bool = False
    user_confirmation_required: bool = True


class TrackingPlan(BaseModel):
    task_type: str = "tracking"
    status: str = "needs_clarification"
    source_strategy: str | None = None
    subject: str | None = None
    source: TrackingPlanSource = Field(default_factory=TrackingPlanSource)
    extraction: TrackingPlanExtraction = Field(default_factory=TrackingPlanExtraction)
    schedule: TrackingPlanSchedule = Field(default_factory=TrackingPlanSchedule)
    view: TrackingPlanView = Field(default_factory=TrackingPlanView)
    safety: TrackingPlanSafety = Field(default_factory=TrackingPlanSafety)
    confidence: float = 0.0
    clarification_questions: list[str] = Field(default_factory=list)
    unsupported_reason: str | None = None
    confirmation_text: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
