from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from embedding_connector_retriever import retrieve_connectors as retrieve_connectors_offline


REGISTRY_PATH = Path(__file__).with_name("connector_registry.json")


@lru_cache(maxsize=1)
def load_registry() -> Dict[str, Any]:
    with REGISTRY_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def list_connectors() -> List[Dict[str, Any]]:
    return load_registry()["connectors"]


def get_connector(name: str) -> Optional[Dict[str, Any]]:
    return next((item for item in list_connectors() if item["name"] == name), None)


def retrieve_connectors(user_query: str, top_k: int = 3) -> List[Dict[str, Any]]:
    """Backward-compatible wrapper over the offline connector retriever.

    This module does not train any model. It queries the connector knowledge
    base stored in connector_registry.json and returns ranked connector matches.
    """

    return retrieve_connectors_offline(user_query, top_k=top_k)
