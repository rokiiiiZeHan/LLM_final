from __future__ import annotations

import builtins
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ViewSpec(BaseModel):
    view_type: str
    title: Optional[str] = None
    description: Optional[str] = None
    primary_chart: Optional[Dict[str, Any]] = None
    table: Optional[Dict[str, Any]] = None
    list: Optional[Dict[str, Any]] = None
    summary_cards: List[Dict[str, Any]] = Field(default_factory=builtins.list)
    warnings: List[str] = Field(default_factory=builtins.list)
