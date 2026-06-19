from __future__ import annotations

import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any


REGISTRY_PATH = Path(__file__).resolve().with_name("connector_registry.json")

# This module does not train an embedding model.
# It performs connector retrieval over connector_registry.json.
# The registry acts as a connector knowledge base, not a training dataset.

KEYWORD_MAP = {
    "weather_connector": [
        "\u5929\u6c14",
        "\u6e29\u5ea6",
        "\u964d\u96e8",
        "\u6e7f\u5ea6",
        "weather",
        "temperature",
        "rain",
        "forecast",
    ],
    "github_trending_connector": [
        "github",
        "repo",
        "repository",
        "star",
        "stars",
        "trending",
        "\u5f00\u6e90",
        "\u4ed3\u5e93",
        "\u9879\u76ee",
        "\u70ed\u95e8",
    ],
    "f1_connector": [
        "f1",
        "formula 1",
        "leclerc",
        "verstappen",
        "lap",
        "\u5708\u901f",
        "\u8f66\u624b",
        "\u8d5b\u8f66",
    ],
    "flight_price_connector": [
        "\u673a\u7968",
        "\u822a\u73ed",
        "\u98de\u673a\u7968",
        "flight",
        "airfare",
        "ticket",
        "price",
        "fare",
    ],
    "news_connector": [
        "\u65b0\u95fb",
        "\u6d88\u606f",
        "summary",
        "weekly",
        "news",
        "headlines",
        "\u8d44\u8baf",
    ],
}


def _normalize_text(text: str) -> str:
    return text.lower()


def _tokenize(text: str) -> list[str]:
    normalized = _normalize_text(text)
    english_tokens = re.findall(r"[a-z0-9_]+", normalized)
    chinese_tokens = re.findall(r"[\u4e00-\u9fff]{1,8}", text)
    return english_tokens + chinese_tokens


@lru_cache(maxsize=1)
def _load_registry() -> dict[str, Any]:
    with REGISTRY_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def build_connector_document(connector: dict) -> str:
    capability_fragments = []
    for capability in connector.get("capabilities", []):
        capability_fragments.extend(
            [
                capability.get("domain", ""),
                capability.get("object_type", ""),
                " ".join(capability.get("supported_operations", [])),
                " ".join(capability.get("supported_metric_intents", [])),
                " ".join(capability.get("required_slots", [])),
                " ".join(capability.get("optional_slots", [])),
                " ".join(capability.get("output_card_types", [])),
                capability.get("notes", ""),
            ]
        )

    parts = [
        connector.get("name", ""),
        connector.get("domain", ""),
        connector.get("official_source", ""),
        connector.get("description", ""),
        " ".join(connector.get("example_queries", [])),
        " ".join(connector.get("supported_card_types", [])),
        " ".join(connector.get("required_fields", [])),
        " ".join(connector.get("optional_fields", [])),
        " ".join(connector.get("allowed_metrics", [])),
        " ".join(connector.get("unsupported", [])),
        " ".join(part for part in capability_fragments if part),
    ]
    return "\n".join(part for part in parts if part)


def _cosine_overlap_score(query_tokens: list[str], doc_tokens: list[str]) -> float:
    query_counts = Counter(query_tokens)
    doc_counts = Counter(doc_tokens)
    all_tokens = set(query_counts) | set(doc_counts)
    numerator = sum(query_counts[token] * doc_counts[token] for token in all_tokens)
    query_norm = math.sqrt(sum(value * value for value in query_counts.values()))
    doc_norm = math.sqrt(sum(value * value for value in doc_counts.values()))
    if query_norm == 0 or doc_norm == 0:
        return 0.0
    return numerator / (query_norm * doc_norm)


def retrieve_connectors(user_query: str, top_k: int = 3) -> list[dict]:
    query = _normalize_text(user_query)
    query_tokens = _tokenize(user_query)
    results = []

    for connector in _load_registry()["connectors"]:
        name = connector["name"]
        document = build_connector_document(connector)
        document_lower = _normalize_text(document)
        document_tokens = _tokenize(document)

        keyword_hits = [
            keyword
            for keyword in KEYWORD_MAP.get(name, [])
            if keyword.lower() in query or keyword in user_query
        ]
        token_overlap = set(query_tokens) & set(document_tokens)
        cosine_score = _cosine_overlap_score(query_tokens, document_tokens)
        score = len(keyword_hits) * 3.0 + len(token_overlap) * 1.2 + cosine_score

        matched_by = []
        if keyword_hits:
            matched_by.append("keyword")
        if token_overlap:
            matched_by.append("token_overlap")
        if not matched_by and connector.get("domain", "").lower() in document_lower:
            matched_by.append("document_fallback")

        results.append(
            {
                "name": name,
                "domain": connector.get("domain", ""),
                "score": round(score, 4),
                "matched_by": matched_by or ["fallback"],
                "description": connector.get("description", ""),
                "official_source": connector.get("official_source", ""),
                "supported_card_types": connector.get("supported_card_types", []),
                "required_fields": connector.get("required_fields", []),
                "optional_fields": connector.get("optional_fields", []),
                "allowed_metrics": connector.get("allowed_metrics", []),
                "source_type": connector.get("source_type", ""),
            }
        )

    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:top_k]


def retrieve_connectors_with_embeddings(user_query: str, top_k: int = 3) -> list[dict]:
    """Optional future extension.

    For now this reuses the offline retriever and does not call any external
    embedding API or train any model.
    """

    return retrieve_connectors(user_query, top_k=top_k)
