from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class DataFieldSpec(BaseModel):
    key: str
    label: str
    role: str
    type: str
    unit: str | None = None
    importance: int = 3
    sortable: bool = False
    default_sort: str | None = None


class DataSpec(BaseModel):
    data_kind: str
    title: str | None = None
    description: str | None = None
    records: list[dict[str, Any]] = Field(default_factory=list)
    fields: list[DataFieldSpec] = Field(default_factory=list)
    summary_record: dict[str, Any] | None = None
    primary_entity_key: str | None = None
    primary_measure_key: str | None = None
    time_key: str | None = None
    link_key: str | None = None
