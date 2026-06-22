from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ParseTaskRequest(BaseModel):
    user_query: str


class VisualizationConfig(BaseModel):
    chart_type: str = "line"
    x_axis: Optional[str] = None
    y_axis: Optional[str] = None
    expected_data_kind: Optional[str] = None
    expected_view_type: Optional[str] = None
    confirmation_text: Optional[str] = None


class CardProposal(BaseModel):
    card_type: str
    title: str
    description: str
    connector: str
    source_type: str = "verified_connector"
    metrics: List[str]
    required_fields: Dict[str, Any] = Field(default_factory=dict)
    visualization: VisualizationConfig = Field(default_factory=VisualizationConfig)


class ParseTaskResponse(BaseModel):
    status: str = "ready"
    domain: str
    entity: Optional[str] = None
    intent: str
    message: str
    proposals: List[CardProposal] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_questions: List[str] = Field(default_factory=list)
    retrieved_connectors: List[str] = Field(default_factory=list)
    planner_source: str = "rule_fallback"
    tracking_plan: Optional[Dict[str, Any]] = None
    llm_confidence: Optional[float] = None
    llm_validation_status: Optional[str] = None
    llm_error: Optional[str] = None
    unsupported_reason: Optional[str] = None
    planner_notes: Optional[str] = None
    resolver_status: Optional[str] = None
    resolver_candidates: List[Dict[str, Any]] = Field(default_factory=list)
    resolver_warnings: List[str] = Field(default_factory=list)
    pending_plan_id: Optional[str] = None
    pending_task_spec: Optional[Dict[str, Any]] = None


class ClarifyTaskRequest(BaseModel):
    pending_plan_id: str
    answer: Optional[str] = None
    selected_candidate_id: Optional[str] = None


class ClarifyTaskResponse(ParseTaskResponse):
    pass


class CancelPendingPlanRequest(BaseModel):
    pending_plan_id: str


class CancelPendingPlanResponse(BaseModel):
    status: str = "cancelled"
    message: str


class PageMonitorFieldCandidate(BaseModel):
    id: str
    label: str
    value: Any
    normalized_value: Any = None
    metric_type: str
    unit: Optional[str] = None
    context: Optional[str] = None
    selector_hint: Optional[str] = None
    confidence: float = 0.0
    source: str = "html_text"
    source_type: Optional[str] = None
    warning: Optional[str] = None
    error_reason: Optional[str] = None
    records: List[Dict[str, Any]] = Field(default_factory=list)


class PageMonitorDiscoverFieldsRequest(BaseModel):
    pending_plan_id: Optional[str] = None
    url: Optional[str] = None
    target_metric: Optional[str] = None
    candidate_labels: List[str] = Field(default_factory=list)


class PageMonitorDiscoverFieldsResponse(BaseModel):
    status: str
    pending_plan_id: Optional[str] = None
    field_candidates: List[PageMonitorFieldCandidate] = Field(default_factory=list)
    message: str
    recoverable: bool = True
    error_reason: Optional[str] = None
    status_code: Optional[int] = None
    final_url: Optional[str] = None


class PageMonitorSelectFieldRequest(BaseModel):
    pending_plan_id: str
    field_id: str


class ValidationRequest(BaseModel):
    proposal: CardProposal


class ValidationResponse(BaseModel):
    is_valid: bool
    errors: List[str] = Field(default_factory=list)


class CreateCardRequest(BaseModel):
    card_type: str
    title: str
    source_type: str = "verified_connector"
    connector: str
    source_config: Dict[str, Any] = Field(default_factory=dict)
    metrics: List[str]
    visualization: VisualizationConfig = Field(default_factory=VisualizationConfig)
    alert_rules: List[Dict[str, Any]] = Field(default_factory=list)
    schedule: Optional[str] = None


class TrackingCard(BaseModel):
    card_id: int
    task_id: int
    card_type: str
    title: str
    source_type: str
    connector: str
    source_config: Dict[str, Any] = Field(default_factory=dict)
    metrics: List[str]
    visualization: VisualizationConfig = Field(default_factory=VisualizationConfig)
    alert_rules: List[Dict[str, Any]] = Field(default_factory=list)
    latest_data: Dict[str, Any] = Field(default_factory=dict)
    history_data: List[Dict[str, Any]] = Field(default_factory=list)
    ai_summary: str = ""
    schedule: Optional[str] = None
    canonical_key: Optional[str] = None
    is_archived: bool = False
    archived_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class CreateCardResponse(BaseModel):
    message: str
    card: TrackingCard
    created: bool = True
    duplicate: bool = False
    existing_card_id: Optional[int] = None


class UpdateCardRequest(BaseModel):
    title: Optional[str] = None
    source_config: Optional[Dict[str, Any]] = None
    schedule: Optional[str] = None
    visualization: Optional[VisualizationConfig] = None


class UpdateCardResponse(BaseModel):
    message: str
    card: Optional[TrackingCard] = None
    updated: bool = True
    duplicate: bool = False
    existing_card_id: Optional[int] = None


class DeleteCardResponse(BaseModel):
    message: str
    archived: bool = True
    card_id: int


class RefreshCardResponse(BaseModel):
    message: str
    card: TrackingCard


class SummaryResponse(BaseModel):
    card_id: int
    ai_summary: str
