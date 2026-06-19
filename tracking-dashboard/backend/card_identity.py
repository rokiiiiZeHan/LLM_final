from __future__ import annotations

import hashlib
import json
from typing import Any


AIRPORT_CODE_KEYS = {"origin", "destination", "airport_code", "from", "to"}
LANGUAGE_KEYS = {"language"}
CITY_NAME_KEYS = {"location_name", "city", "driver_name"}


def normalize_source_config(source_config: dict) -> dict:
    return _normalize_value(source_config, parent_key=None) or {}


def build_canonical_key(connector: str, card_type: str, source_config: dict) -> str:
    normalized = normalize_source_config(source_config)
    payload = {
        "connector": connector.strip(),
        "card_type": card_type.strip(),
        "source_config": normalized,
    }
    stable_json = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(stable_json.encode("utf-8")).hexdigest()


def _normalize_value(value: Any, parent_key: str | None) -> Any:
    if value is None:
        return None

    if isinstance(value, str):
        normalized = value.strip()
        if normalized == "":
            return None
        if parent_key in AIRPORT_CODE_KEYS:
            return normalized.upper()
        if parent_key in LANGUAGE_KEYS:
            return _normalize_language(normalized)
        if parent_key in CITY_NAME_KEYS:
            return " ".join(normalized.split())
        if len(normalized) == 3 and normalized.isalpha() and parent_key in AIRPORT_CODE_KEYS:
            return normalized.upper()
        return normalized

    if isinstance(value, dict):
        normalized_dict = {}
        for key in sorted(value):
            normalized_item = _normalize_value(value[key], parent_key=key)
            if normalized_item in (None, "", [], {}):
                continue
            normalized_dict[key] = normalized_item
        return normalized_dict

    if isinstance(value, list):
        normalized_list = []
        for item in value:
            normalized_item = _normalize_value(item, parent_key=parent_key)
            if normalized_item in (None, "", [], {}):
                continue
            normalized_list.append(normalized_item)
        return normalized_list

    return value


def _normalize_language(value: str) -> str:
    lowered = value.lower()
    if lowered == "js":
        return "JavaScript"
    if lowered == "ts":
        return "TypeScript"
    if lowered == "cpp":
        return "C++"
    if lowered == "golang":
        return "Go"
    if lowered == "python":
        return "Python"
    if lowered == "javascript":
        return "JavaScript"
    if lowered == "typescript":
        return "TypeScript"
    if lowered == "java":
        return "Java"
    if lowered == "rust":
        return "Rust"
    if lowered == "go":
        return "Go"
    return value.strip()
