from __future__ import annotations

import re
from typing import Any

import requests

from connector_retriever import get_connector


LOCATION_SEED_ALIASES = {
    "新加坡": {"location_name": "Singapore", "latitude": 1.3521, "longitude": 103.8198, "country": "Singapore"},
    "singapore": {"location_name": "Singapore", "latitude": 1.3521, "longitude": 103.8198, "country": "Singapore"},
    "石家庄": {"location_name": "Shijiazhuang", "latitude": 38.0428, "longitude": 114.5149, "country": "China"},
    "shijiazhuang": {"location_name": "Shijiazhuang", "latitude": 38.0428, "longitude": 114.5149, "country": "China"},
    "赫尔辛基": {"location_name": "Helsinki", "latitude": 60.1699, "longitude": 24.9384, "country": "Finland"},
    "helsinki": {"location_name": "Helsinki", "latitude": 60.1699, "longitude": 24.9384, "country": "Finland"},
}

FLIGHT_PLACE_ALIASES = {
    "singapore": {"code": "SIN", "label": "Singapore", "country": "Singapore"},
    "新加坡": {"code": "SIN", "label": "Singapore", "country": "Singapore"},
    "tokyo": {"code": "TYO", "label": "Tokyo", "country": "Japan"},
    "东京": {"code": "TYO", "label": "Tokyo", "country": "Japan"},
    "beijing": {"code": "BJS", "label": "Beijing", "country": "China"},
    "北京": {"code": "BJS", "label": "Beijing", "country": "China"},
    "shanghai": {"code": "SHA", "label": "Shanghai", "country": "China"},
    "上海": {"code": "SHA", "label": "Shanghai", "country": "China"},
    "haikou": {"code": "HAK", "label": "Haikou", "country": "China"},
    "海口": {"code": "HAK", "label": "Haikou", "country": "China"},
    "shijiazhuang": {"code": "SJW", "label": "Shijiazhuang", "country": "China"},
    "石家庄": {"code": "SJW", "label": "Shijiazhuang", "country": "China"},
    "london": {"code": "LON", "label": "London", "country": "United Kingdom"},
    "伦敦": {"code": "LON", "label": "London", "country": "United Kingdom"},
    "paris": {"code": "PAR", "label": "Paris", "country": "France"},
    "巴黎": {"code": "PAR", "label": "Paris", "country": "France"},
}

GITHUB_LANGUAGE_ALIASES = {
    "python": "Python",
    "javascript": "JavaScript",
    "js": "JavaScript",
    "typescript": "TypeScript",
    "ts": "TypeScript",
    "c++": "C++",
    "cpp": "C++",
    "go": "Go",
    "golang": "Go",
    "rust": "Rust",
}

PAGE_MONITOR_FALLBACK_LABELS = {
    "price": ["price", "价格", "售价", "amount", "$", "¥"],
    "stock": ["stock", "inventory", "库存", "in stock"],
    "ranking": ["ranking", "rank", "排行", "排名"],
    "points": ["points", "score", "积分", "得分"],
    "temperature": ["temperature", "temp", "温度"],
}

F1_CONSTRUCTOR_ALIASES = {
    "ferrari": {"constructor": "Ferrari", "aliases": ["Ferrari", "法拉利"]},
    "法拉利": {"constructor": "Ferrari", "aliases": ["Ferrari", "法拉利"]},
    "mclaren": {"constructor": "McLaren", "aliases": ["McLaren", "迈凯伦"]},
    "迈凯伦": {"constructor": "McLaren", "aliases": ["McLaren", "迈凯伦"]},
    "mercedes": {"constructor": "Mercedes", "aliases": ["Mercedes", "梅赛德斯"]},
    "梅赛德斯": {"constructor": "Mercedes", "aliases": ["Mercedes", "梅赛德斯"]},
    "red bull": {"constructor": "Red Bull", "aliases": ["Red Bull", "红牛"]},
    "redbull": {"constructor": "Red Bull", "aliases": ["Red Bull", "红牛"]},
    "红牛": {"constructor": "Red Bull", "aliases": ["Red Bull", "红牛"]},
    "aston martin": {"constructor": "Aston Martin", "aliases": ["Aston Martin", "阿斯顿马丁"]},
    "阿斯顿马丁": {"constructor": "Aston Martin", "aliases": ["Aston Martin", "阿斯顿马丁"]},
}

F1_CONSTRUCTOR_ALIAS_INDEX = {
    "ferrari": {"constructor": "Ferrari", "aliases": ["Ferrari", "\u6cd5\u62c9\u5229"]},
    "\u6cd5\u62c9\u5229": {"constructor": "Ferrari", "aliases": ["Ferrari", "\u6cd5\u62c9\u5229"]},
    "mclaren": {"constructor": "McLaren", "aliases": ["McLaren", "\u8fc8\u51ef\u4f26"]},
    "\u8fc8\u51ef\u4f26": {"constructor": "McLaren", "aliases": ["McLaren", "\u8fc8\u51ef\u4f26"]},
    "mercedes": {"constructor": "Mercedes", "aliases": ["Mercedes", "Mercedes-AMG", "Mercedes team", "\u6885\u8d5b\u5fb7\u65af", "\u5954\u9a70"]},
    "mercedes-amg": {"constructor": "Mercedes", "aliases": ["Mercedes", "Mercedes-AMG", "Mercedes team", "\u6885\u8d5b\u5fb7\u65af", "\u5954\u9a70"]},
    "mercedes team": {"constructor": "Mercedes", "aliases": ["Mercedes", "Mercedes-AMG", "Mercedes team", "\u6885\u8d5b\u5fb7\u65af", "\u5954\u9a70"]},
    "\u6885\u8d5b\u5fb7\u65af": {"constructor": "Mercedes", "aliases": ["Mercedes", "Mercedes-AMG", "Mercedes team", "\u6885\u8d5b\u5fb7\u65af", "\u5954\u9a70"]},
    "\u5954\u9a70": {"constructor": "Mercedes", "aliases": ["Mercedes", "Mercedes-AMG", "Mercedes team", "\u6885\u8d5b\u5fb7\u65af", "\u5954\u9a70"]},
    "red bull": {"constructor": "Red Bull", "aliases": ["Red Bull", "\u7ea2\u725b"]},
    "redbull": {"constructor": "Red Bull", "aliases": ["Red Bull", "\u7ea2\u725b"]},
    "\u7ea2\u725b": {"constructor": "Red Bull", "aliases": ["Red Bull", "\u7ea2\u725b"]},
    "aston martin": {"constructor": "Aston Martin", "aliases": ["Aston Martin", "\u963f\u65af\u987f\u9a6c\u4e01"]},
    "\u963f\u65af\u987f\u9a6c\u4e01": {"constructor": "Aston Martin", "aliases": ["Aston Martin", "\u963f\u65af\u987f\u9a6c\u4e01"]},
}

GEOCODER_URL = "https://nominatim.openstreetmap.org/search"
GEOCODER_HEADERS = {"User-Agent": "LLM-Tracking-Dashboard/1.0"}


def resolve_entities(task_spec: dict[str, Any], tracking_plan: dict[str, Any]) -> dict[str, Any]:
    domain = task_spec.get("domain")
    source_strategy = tracking_plan.get("source_strategy")

    if source_strategy == "page_monitor":
        return _resolve_page_monitor(task_spec, tracking_plan)
    if domain == "weather":
        raw_value = task_spec.get("target_entity") or task_spec.get("extracted_slots", {}).get("location_name")
        return resolve_location(raw_value or "", context={"task_spec": task_spec, "tracking_plan": tracking_plan})
    if domain == "f1":
        object_type = task_spec.get("object_type")
        extracted_slots = task_spec.get("extracted_slots", {})
        if object_type == "f1_constructor":
            raw_value = task_spec.get("target_entity") or extracted_slots.get("constructor")
            return resolve_f1_constructor(raw_value or "", context={"task_spec": task_spec, "tracking_plan": tracking_plan})
        if object_type == "f1_race":
            return {
                "status": "resolved",
                "entity_type": "f1_race",
                "raw_value": task_spec.get("target_entity") or "latest_race",
                "selected": {"race_name": task_spec.get("target_entity") or "latest_race"},
                "candidates": [],
                "updates": {"metric_intent": "race_results"},
                "missing_slots": [],
                "clarification_questions": [],
                "warnings": [],
                "source": "rule_inference",
            }
        raw_value = task_spec.get("target_entity") or extracted_slots.get("driver_name")
        return resolve_f1_driver(raw_value or "", context={"task_spec": task_spec, "tracking_plan": tracking_plan})
    if domain == "flight_price":
        extracted_slots = task_spec.get("extracted_slots", {})
        origin = resolve_flight_place(extracted_slots.get("origin", ""), context={"slot": "origin"})
        destination = resolve_flight_place(extracted_slots.get("destination", ""), context={"slot": "destination"})
        return _merge_resolution_results("flight_route", [origin, destination])
    if domain == "github":
        github_filters = {}
        github_filters.update(task_spec.get("filters", {}) or {})
        github_filters.update(task_spec.get("extracted_slots", {}) or {})
        return resolve_github_filters(github_filters)
    return {
        "status": "skipped",
        "entity_type": domain or "unknown",
        "raw_value": None,
        "selected": None,
        "candidates": [],
        "updates": {},
        "missing_slots": [],
        "clarification_questions": [],
        "warnings": [],
        "source": "none",
    }


def resolve_entity(entity_type: str, raw_value: str, context: dict | None = None) -> dict[str, Any]:
    if entity_type == "location":
        return resolve_location(raw_value, context=context)
    if entity_type == "f1_driver":
        return resolve_f1_driver(raw_value, context=context)
    if entity_type == "f1_constructor":
        return resolve_f1_constructor(raw_value, context=context)
    if entity_type == "flight_place":
        return resolve_flight_place(raw_value, context=context)
    return {
        "status": "skipped",
        "entity_type": entity_type,
        "raw_value": raw_value,
        "selected": None,
        "candidates": [],
        "updates": {},
        "missing_slots": [],
        "clarification_questions": [],
        "warnings": [f"Unsupported resolver entity_type: {entity_type}"],
        "source": "none",
    }


def resolve_location(location_name: str, context: dict | None = None) -> dict[str, Any]:
    raw_value = (location_name or "").strip()
    if not raw_value:
        return _unresolved("location", raw_value, ["location_name"], ["Please provide a more specific location."])

    cache_hit = LOCATION_SEED_ALIASES.get(raw_value) or LOCATION_SEED_ALIASES.get(raw_value.lower())
    if cache_hit:
        return _resolved(
            "location",
            raw_value,
            selected=cache_hit,
            updates={
                "location_name": cache_hit["location_name"],
                "latitude": cache_hit["latitude"],
                "longitude": cache_hit["longitude"],
            },
            source="cache",
        )

    geocoded = _geocode_location(raw_value)
    if geocoded["status"] != "resolved":
        return geocoded
    return geocoded


def resolve_f1_driver(driver_name: str, context: dict | None = None) -> dict[str, Any]:
    raw_value = (driver_name or "").strip()
    if not raw_value:
        task_spec = (context or {}).get("task_spec") or {}
        metric_intent = task_spec.get("metric_intent")
        if metric_intent in {"driver_points", "constructor_points", "points"}:
            question = "Which F1 driver or constructor/team do you want to track points for?"
        else:
            question = "Which F1 driver should be tracked?"
        return _unresolved("f1_driver", raw_value, ["driver_name"], [question])

    connector_index = [item for item in load_connector_entity_index("f1_connector") if item.get("entity_type") == "f1_driver"]
    matches = _match_entity_candidates(raw_value, connector_index, alias_key="aliases", label_key="driver_name")
    if len(matches) == 1:
        selected = matches[0]
        return _resolved(
            "f1_driver",
            raw_value,
            selected=selected,
            updates={"driver_name": selected["driver_name"], "driver_number": selected["driver_number"]},
            source="connector_entity_index",
        )
    if len(matches) > 1:
        return _ambiguous(
            "f1_driver",
            raw_value,
            candidates=_normalize_f1_candidates(matches, "connector_entity_index"),
            question=f"Multiple F1 drivers matched '{raw_value}'. Which one do you mean?",
            source="connector_entity_index",
        )

    fallback = _match_entity_candidates(raw_value, _fallback_f1_entities(), alias_key="aliases", label_key="driver_name")
    if len(fallback) == 1:
        selected = fallback[0]
        return _resolved(
            "f1_driver",
            raw_value,
            selected=selected,
            updates={"driver_name": selected["driver_name"], "driver_number": selected["driver_number"]},
            source="fallback_alias",
        )

    return _unresolved(
        "f1_driver",
        raw_value,
        ["driver_name"],
        [f"I could not resolve the F1 driver '{raw_value}'. Please provide the full driver name."],
        source="none",
    )


def resolve_f1_constructor(constructor_name: str, context: dict | None = None) -> dict[str, Any]:
    raw_value = (constructor_name or "").strip()
    if not raw_value:
        return _unresolved("f1_constructor", raw_value, ["constructor"], ["Which F1 constructor should be tracked?"])

    connector_index = [item for item in load_connector_entity_index("f1_connector") if item.get("entity_type") == "f1_constructor"]
    matches = _match_entity_candidates(raw_value, connector_index, alias_key="aliases", label_key="constructor")
    if len(matches) == 1:
        selected = matches[0]
        return _resolved(
            "f1_constructor",
            raw_value,
            selected=selected,
            updates={"constructor": selected["constructor"]},
            source="connector_entity_index",
        )

    fallback = _match_entity_candidates(raw_value, _fallback_f1_constructors(), alias_key="aliases", label_key="constructor")
    if len(fallback) == 1:
        selected = fallback[0]
        return _resolved(
            "f1_constructor",
            raw_value,
            selected=selected,
            updates={"constructor": selected["constructor"]},
            source="fallback_alias",
        )

    return _unresolved(
        "f1_constructor",
        raw_value,
        ["constructor"],
        [f"I could not resolve the F1 constructor '{raw_value}'. Please provide the team name."],
        source="none",
    )


def resolve_flight_place(place_name: str, context: dict | None = None) -> dict[str, Any]:
    raw_value = (place_name or "").strip()
    slot = (context or {}).get("slot", "place")
    if not raw_value:
        return _unresolved("flight_place", raw_value, [slot], [f"Please provide the {slot} airport or city."])

    normalized = raw_value.lower()
    if re.fullmatch(r"[A-Z]{3}", raw_value.upper()):
        return _resolved(
            "flight_place",
            raw_value,
            selected={"code": raw_value.upper(), "label": raw_value.upper()},
            updates={slot: raw_value.upper()},
            source="llm_output",
        )

    cache_hit = FLIGHT_PLACE_ALIASES.get(normalized) or FLIGHT_PLACE_ALIASES.get(raw_value)
    if cache_hit:
        return _resolved(
            "flight_place",
            raw_value,
            selected=cache_hit,
            updates={slot: cache_hit["code"]},
            source="fallback_alias",
        )

    return _unresolved(
        "flight_place",
        raw_value,
        [slot],
        [f"I could not map '{raw_value}' to a demo airport code. Please provide a clearer city or airport code."],
        source="none",
    )


def resolve_github_filters(filters: dict[str, Any]) -> dict[str, Any]:
    updates: dict[str, Any] = {}
    warnings: list[str] = []
    language = filters.get("language")
    if isinstance(language, str):
        normalized_language = GITHUB_LANGUAGE_ALIASES.get(language.lower())
        if normalized_language:
            updates["language"] = normalized_language
        else:
            warnings.append(f"Unknown GitHub language alias: {language}")

    days = filters.get("days")
    if days in (None, ""):
        updates["days"] = 7
    elif isinstance(days, str):
        lowered = days.lower()
        if lowered in {"week", "一周", "7天"}:
            updates["days"] = 7
        elif lowered in {"month", "一个月", "30天"}:
            updates["days"] = 30
    updates["limit"] = filters.get("limit") or 10

    return {
        "status": "resolved",
        "entity_type": "github_filters",
        "raw_value": str(filters),
        "selected": {"filters": updates},
        "candidates": [],
        "updates": updates,
        "missing_slots": [],
        "clarification_questions": [],
        "warnings": warnings,
        "source": "fallback_alias" if updates else "none",
    }


def load_connector_entity_index(connector_name: str) -> list[dict[str, Any]]:
    connector = get_connector(connector_name) or {}
    return connector.get("supported_entities", [])


def _resolve_page_monitor(task_spec: dict[str, Any], tracking_plan: dict[str, Any]) -> dict[str, Any]:
    source = tracking_plan.get("source") or {}
    extraction = tracking_plan.get("extraction") or {}
    url = source.get("url")
    target_metric = extraction.get("target_metric") or task_spec.get("metric_intent") or "price"
    candidate_labels = extraction.get("candidate_labels") or _build_candidate_labels(target_metric, task_spec.get("raw_query", ""))
    updates = {"candidate_labels": candidate_labels}

    if not url:
        raw_query = (task_spec.get("raw_query") or "").lower()
        if "nba" in raw_query and any(token in raw_query for token in ("game", "games", "score", "scores", "scoreboard")):
            question = "Please provide the NBA games page URL you want to monitor, for example https://www.nba.com/games."
        else:
            question = "Please provide the public page URL you want to monitor."
        return {
            "status": "unresolved",
            "entity_type": "page_monitor",
            "raw_value": task_spec.get("raw_query"),
            "selected": None,
            "candidates": [],
            "updates": updates,
            "missing_slots": ["url"],
            "clarification_questions": [question],
            "warnings": [],
            "source": "llm_output",
        }

    return {
        "status": "resolved",
        "entity_type": "page_monitor",
        "raw_value": url,
        "selected": {"url": url, "candidate_labels": candidate_labels},
        "candidates": [],
        "updates": updates,
        "missing_slots": [],
        "clarification_questions": [],
        "warnings": [],
        "source": "llm_output",
    }


def _build_candidate_labels(target_metric: str, raw_query: str) -> list[str]:
    labels = list(PAGE_MONITOR_FALLBACK_LABELS.get(target_metric, []))
    query = raw_query.lower()
    if "price" in query or "价格" in raw_query:
        labels.extend(PAGE_MONITOR_FALLBACK_LABELS["price"])
    if "stock" in query or "库存" in raw_query:
        labels.extend(PAGE_MONITOR_FALLBACK_LABELS["stock"])
    deduped: list[str] = []
    for label in labels:
        if label not in deduped:
            deduped.append(label)
    return deduped


def _match_entity_candidates(raw_value: str, candidates: list[dict[str, Any]], alias_key: str, label_key: str) -> list[dict[str, Any]]:
    needle = raw_value.lower()
    matches: list[dict[str, Any]] = []
    for item in candidates:
        aliases = [str(alias).lower() for alias in item.get(alias_key, [])]
        label = str(item.get(label_key, "")).lower()
        if needle == label or needle in aliases:
            matches.append(item)
    return matches


def _candidate_id(index: int) -> str:
    return f"candidate_{index}"


def _normalize_location_candidates(candidates: list[dict[str, Any]], source: str) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for index, candidate in enumerate(candidates, start=1):
        label = candidate.get("location_name") or candidate.get("label") or f"Location {index}"
        updates = {
            "location_name": str(label).split(",")[0],
            "latitude": candidate.get("latitude"),
            "longitude": candidate.get("longitude"),
        }
        normalized.append(
            {
                "id": _candidate_id(index),
                "label": label,
                "entity_type": candidate.get("type") or candidate.get("entity_type") or "location",
                "source": source,
                "updates": updates,
                **candidate,
            }
        )
    return normalized


def _normalize_f1_candidates(candidates: list[dict[str, Any]], source: str, *, entity_type: str = "f1_driver") -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []
    for index, candidate in enumerate(candidates, start=1):
        label = candidate.get("driver_name") or candidate.get("constructor") or f"Candidate {index}"
        updates = (
            {"driver_name": candidate.get("driver_name"), "driver_number": candidate.get("driver_number")}
            if entity_type == "f1_driver"
            else {"constructor": candidate.get("constructor")}
        )
        normalized.append(
            {
                "id": _candidate_id(index),
                "label": label,
                "entity_type": entity_type,
                "source": source,
                "updates": updates,
                **candidate,
            }
        )
    return normalized


def _merge_resolution_results(entity_type: str, results: list[dict[str, Any]]) -> dict[str, Any]:
    statuses = [result["status"] for result in results]
    if any(status == "ambiguous" for status in statuses):
        combined_candidates = [candidate for result in results for candidate in result.get("candidates", [])]
        combined_questions = [question for result in results for question in result.get("clarification_questions", [])]
        return {
            "status": "ambiguous",
            "entity_type": entity_type,
            "raw_value": None,
            "selected": None,
            "candidates": combined_candidates,
            "updates": {},
            "missing_slots": [slot for result in results for slot in result.get("missing_slots", [])],
            "clarification_questions": combined_questions,
            "warnings": [warning for result in results for warning in result.get("warnings", [])],
            "source": "fallback_alias",
        }
    if any(status == "unresolved" for status in statuses):
        return {
            "status": "unresolved",
            "entity_type": entity_type,
            "raw_value": None,
            "selected": None,
            "candidates": [],
            "updates": {key: value for result in results for key, value in result.get("updates", {}).items()},
            "missing_slots": [slot for result in results for slot in result.get("missing_slots", [])],
            "clarification_questions": [question for result in results for question in result.get("clarification_questions", [])],
            "warnings": [warning for result in results for warning in result.get("warnings", [])],
            "source": "fallback_alias",
        }
    return {
        "status": "resolved",
        "entity_type": entity_type,
        "raw_value": None,
        "selected": [result.get("selected") for result in results],
        "candidates": [],
        "updates": {key: value for result in results for key, value in result.get("updates", {}).items()},
        "missing_slots": [],
        "clarification_questions": [],
        "warnings": [warning for result in results for warning in result.get("warnings", [])],
        "source": "fallback_alias",
    }


def _geocode_location(raw_value: str) -> dict[str, Any]:
    try:
        response = requests.get(
            GEOCODER_URL,
            params={"q": raw_value, "format": "jsonv2", "limit": 5},
            headers=GEOCODER_HEADERS,
            timeout=6,
        )
        response.raise_for_status()
        items = response.json()
    except Exception as exc:
        return _unresolved(
            "location",
            raw_value,
            ["latitude", "longitude"],
            [f"I could not resolve the location '{raw_value}'. Please provide a more specific place name."],
            warnings=[f"Geocoding failed: {exc.__class__.__name__}"],
            source="geocoder",
        )

    if not items:
        return _unresolved(
            "location",
            raw_value,
            ["latitude", "longitude"],
            [f"I could not resolve the location '{raw_value}'. Please provide a more specific place name."],
            source="geocoder",
        )

    candidates = [
        {
            "location_name": item.get("display_name"),
            "latitude": float(item["lat"]),
            "longitude": float(item["lon"]),
            "class": item.get("class"),
            "type": item.get("type"),
        }
        for item in items[:5]
    ]

    if len(candidates) > 1:
        unique_primary_names = {candidate["location_name"].split(",")[0] for candidate in candidates}
        if len(unique_primary_names) > 1:
            return _ambiguous(
                "location",
                raw_value,
                candidates=_normalize_location_candidates(candidates, "geocoder"),
                question=f"Multiple locations matched '{raw_value}'. Which one do you mean?",
                source="geocoder",
            )

    selected = candidates[0]
    return _resolved(
        "location",
        raw_value,
        selected=selected,
        updates={
            "location_name": selected["location_name"].split(",")[0],
            "latitude": selected["latitude"],
            "longitude": selected["longitude"],
        },
        source="geocoder",
    )


def _fallback_f1_entities() -> list[dict[str, Any]]:
    return [
        {"driver_name": "Charles Leclerc", "driver_number": 16, "aliases": ["Leclerc", "Charles Leclerc", "勒克莱尔"]},
        {"driver_name": "Max Verstappen", "driver_number": 1, "aliases": ["Verstappen", "Max Verstappen", "维斯塔潘"]},
        {"driver_name": "Lewis Hamilton", "driver_number": 44, "aliases": ["Hamilton", "Lewis Hamilton", "汉密尔顿"]},
        {"driver_name": "Lando Norris", "driver_number": 4, "aliases": ["Norris", "Lando Norris", "诺里斯"]},
        {"driver_name": "Oscar Piastri", "driver_number": 81, "aliases": ["Piastri", "Oscar Piastri", "皮亚斯特里"]},
        {"driver_name": "George Russell", "driver_number": 63, "aliases": ["Russell", "George Russell", "拉塞尔"]},
        {"driver_name": "Carlos Sainz", "driver_number": 55, "aliases": ["Sainz", "Carlos Sainz", "塞恩斯"]},
    ]


def _fallback_f1_constructors() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in F1_CONSTRUCTOR_ALIAS_INDEX.values():
        constructor = entry["constructor"]
        if constructor in seen:
            continue
        seen.add(constructor)
        items.append({"constructor": constructor, "aliases": entry["aliases"]})
    return items


def _resolved(entity_type: str, raw_value: str, selected: dict[str, Any], updates: dict[str, Any], source: str) -> dict[str, Any]:
    return {
        "status": "resolved",
        "entity_type": entity_type,
        "raw_value": raw_value,
        "selected": selected,
        "candidates": [],
        "updates": updates,
        "missing_slots": [],
        "clarification_questions": [],
        "warnings": [],
        "source": source,
    }


def _ambiguous(entity_type: str, raw_value: str, candidates: list[dict[str, Any]], question: str, source: str) -> dict[str, Any]:
    return {
        "status": "ambiguous",
        "entity_type": entity_type,
        "raw_value": raw_value,
        "selected": None,
        "candidates": candidates,
        "updates": {},
        "missing_slots": [],
        "clarification_questions": [question],
        "warnings": [],
        "source": source,
    }


def _unresolved(
    entity_type: str,
    raw_value: str,
    missing_slots: list[str],
    questions: list[str],
    warnings: list[str] | None = None,
    source: str = "none",
) -> dict[str, Any]:
    return {
        "status": "unresolved",
        "entity_type": entity_type,
        "raw_value": raw_value,
        "selected": None,
        "candidates": [],
        "updates": {},
        "missing_slots": missing_slots,
        "clarification_questions": questions,
        "warnings": warnings or [],
        "source": source,
    }
