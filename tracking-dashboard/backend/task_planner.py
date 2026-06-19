from __future__ import annotations

import re

from task_spec import TaskSpec


WEATHER_LOCATIONS = [
    (("singapore", "\u65b0\u52a0\u5761"), {"latitude": 1.3521, "longitude": 103.8198, "location_name": "Singapore"}),
    (("tokyo", "\u4e1c\u4eac"), {"latitude": 35.6762, "longitude": 139.6503, "location_name": "Tokyo"}),
    (("london", "\u4f26\u6566"), {"latitude": 51.5072, "longitude": -0.1276, "location_name": "London"}),
    (("paris", "\u5df4\u9ece"), {"latitude": 48.8566, "longitude": 2.3522, "location_name": "Paris"}),
    (("beijing", "\u5317\u4eac"), {"latitude": 39.9042, "longitude": 116.4074, "location_name": "Beijing"}),
    (("shanghai", "\u4e0a\u6d77"), {"latitude": 31.2304, "longitude": 121.4737, "location_name": "Shanghai"}),
]

FLIGHT_CITY_ALIASES = {
    "singapore": "SIN",
    "\u65b0\u52a0\u5761": "SIN",
    "tokyo": "TYO",
    "\u4e1c\u4eac": "TYO",
    "beijing": "BJS",
    "\u5317\u4eac": "BJS",
    "shanghai": "SHA",
    "\u4e0a\u6d77": "SHA",
    "haikou": "HAK",
    "\u6d77\u53e3": "HAK",
    "shijiazhuang": "SJW",
    "\u77f3\u5bb6\u5e84": "SJW",
    "london": "LON",
    "\u4f26\u6566": "LON",
    "paris": "PAR",
    "\u5df4\u9ece": "PAR",
}

DRIVER_ALIASES = [
    (("leclerc", "charles leclerc", "\u52d2\u514b\u83b1\u5c14"), {"driver_number": 16, "driver_name": "Charles Leclerc"}),
    (("verstappen", "max verstappen", "\u7ef4\u65af\u5854\u6f58"), {"driver_number": 1, "driver_name": "Max Verstappen"}),
    (("hamilton", "lewis hamilton", "\u6c49\u5bc6\u5c14\u987f"), {"driver_number": 44, "driver_name": "Lewis Hamilton"}),
    (("norris", "lando norris", "\u8bfa\u91cc\u65af"), {"driver_number": 4, "driver_name": "Lando Norris"}),
    (("piastri", "oscar piastri", "\u76ae\u4e9a\u65af\u7279\u91cc"), {"driver_number": 81, "driver_name": "Oscar Piastri"}),
    (("russell", "george russell", "\u62c9\u585e\u5c14"), {"driver_number": 63, "driver_name": "George Russell"}),
    (("sainz", "carlos sainz", "\u585e\u6069\u65af"), {"driver_number": 55, "driver_name": "Carlos Sainz"}),
]

LANGUAGE_ALIASES = {
    "python": "Python",
    "javascript": "JavaScript",
    "js": "JavaScript",
    "typescript": "TypeScript",
    "ts": "TypeScript",
    "java": "Java",
    "c++": "C++",
    "cpp": "C++",
    "go": "Go",
    "golang": "Go",
    "rust": "Rust",
}

WEATHER_KEYWORDS = [
    "weather",
    "forecast",
    "temperature",
    "rain",
    "humidity",
    "\u5929\u6c14",
    "\u9884\u62a5",
    "\u6e29\u5ea6",
    "\u964d\u96e8",
    "\u6e7f\u5ea6",
]
GITHUB_KEYWORDS = [
    "github",
    "repo",
    "repository",
    "repositories",
    "star",
    "stars",
    "trending",
    "\u4ed3\u5e93",
    "\u9879\u76ee",
    "\u70ed\u95e8",
]
F1_KEYWORDS = [
    "f1",
    "formula 1",
    "lap",
    "laps",
    "\u5708\u901f",
    "\u8f66\u624b",
    "\u6bd4\u8d5b",
]
FLIGHT_KEYWORDS = [
    "flight",
    "airfare",
    "fare",
    "\u673a\u7968",
    "\u822a\u73ed",
]
TICKET_KEYWORDS = [
    "ticket",
    "tickets",
    "\u95e8\u7968",
    "\u7968",
]
PRICE_KEYWORDS = [
    "price",
    "prices",
    "pricing",
    "\u4ef7\u683c",
    "\u4ef7",
]
SPORTS_KEYWORDS = [
    "nba",
    "premier league",
    "epl",
    "\u7403\u961f",
    "\u8054\u8d5b",
]
SHOPPING_KEYWORDS = [
    "bread",
    "\u9762\u5305",
    "\u5546\u54c1",
    "\u7269\u4ef7",
]
RESULT_KEYWORDS = [
    "result",
    "standing",
    "standings",
    "position",
    "points",
    "\u6210\u7ee9",
    "\u6392\u540d",
    "\u79ef\u5206",
]
NEWS_KEYWORDS = [
    "news",
    "headline",
    "summary",
    "\u65b0\u95fb",
    "\u6458\u8981",
]


def build_task_spec(user_query: str) -> TaskSpec:
    query = user_query.lower()

    if _is_event_ticket_query(user_query, query):
        target_entity = "F1" if "f1" in query else None
        return TaskSpec(
            raw_query=user_query,
            domain="event_ticket",
            object_type="event_ticket",
            target_entity=target_entity,
            operation="track_price",
            metric_intent="price",
            required_slots=["event_name"],
            extracted_slots={"event_name": target_entity} if target_entity else {},
            confidence=0.85,
            unsupported_reason="Current connectors do not support event ticket price tracking.",
        )

    if _is_shopping_price_query(user_query, query):
        target_entity = _extract_commodity(user_query, query)
        extracted_slots = {"item_name": target_entity} if target_entity else {}
        return TaskSpec(
            raw_query=user_query,
            domain="shopping_price",
            object_type="commodity",
            target_entity=target_entity,
            operation="track_price",
            metric_intent="price",
            required_slots=["item_name"],
            extracted_slots=extracted_slots,
            confidence=0.8,
            unsupported_reason="Current connectors do not support commodity or food price tracking.",
        )

    if _is_weather_query(user_query, query):
        location = _extract_weather_location(user_query)
        metric_intent = _extract_weather_metric_intent(user_query, query)
        return TaskSpec(
            raw_query=user_query,
            domain="weather",
            object_type="city_weather",
            target_entity=location.get("location_name") if location else None,
            operation="track_trend",
            metric_intent=metric_intent,
            time_scope="current_and_forecast",
            required_slots=["latitude", "longitude"],
            extracted_slots=location or {},
            confidence=0.88 if location else 0.78,
        )

    if _is_github_query(user_query, query):
        language = _extract_language(user_query)
        days = _extract_days(user_query)
        limit = _extract_limit(user_query)
        extracted_slots = {"days": days, "limit": limit}
        if language:
            extracted_slots["language"] = language
        return TaskSpec(
            raw_query=user_query,
            domain="github",
            object_type="repository",
            target_entity=language,
            operation="top_n_ranking",
            metric_intent="stars",
            time_scope=f"{days}d",
            required_slots=["days"],
            extracted_slots=extracted_slots,
            confidence=0.9,
        )

    if _is_f1_query(user_query, query):
        driver = _extract_driver(user_query)
        metric_intent = "result_or_standing" if _contains_any(user_query, query, RESULT_KEYWORDS) else "lap_duration"
        extracted_slots = dict(driver or {})
        if metric_intent == "lap_duration" and driver:
            extracted_slots.setdefault("session_key", "latest")
        return TaskSpec(
            raw_query=user_query,
            domain="f1",
            object_type="f1_driver",
            target_entity=driver.get("driver_name") if driver else None,
            operation="track_performance",
            metric_intent=metric_intent,
            time_scope="recent" if metric_intent == "lap_duration" else None,
            required_slots=["driver_number"],
            extracted_slots=extracted_slots,
            confidence=0.86 if driver else 0.72,
        )

    if _is_flight_price_query(user_query, query):
        origin, destination = _extract_flight_route(user_query)
        departure_date = _extract_departure_date(user_query)
        extracted_slots: dict[str, object] = {}
        if origin:
            extracted_slots["origin"] = origin
        if destination:
            extracted_slots["destination"] = destination
        if departure_date:
            extracted_slots["departure_date"] = departure_date
        return TaskSpec(
            raw_query=user_query,
            domain="flight_price",
            object_type="flight_route",
            target_entity=f"{origin}-{destination}" if origin and destination else None,
            operation="track_price",
            metric_intent="price",
            required_slots=["origin", "destination", "departure_date"],
            extracted_slots=extracted_slots,
            confidence=0.9 if len(extracted_slots) >= 2 else 0.78,
        )

    if _is_sports_query(user_query, query):
        target_entity = _extract_sports_target(user_query, query)
        return TaskSpec(
            raw_query=user_query,
            domain="sports",
            object_type="sports_league" if target_entity == "NBA" else "sports_team",
            target_entity=target_entity,
            operation="track_status",
            metric_intent="unknown",
            required_slots=[],
            extracted_slots={"league_name": target_entity} if target_entity else {},
            confidence=0.68,
            unsupported_reason="Current connectors do not support general sports league or team tracking.",
        )

    if _is_news_query(user_query, query):
        keyword = _extract_news_keyword(user_query)
        extracted_slots = {"keywords": keyword} if keyword else {}
        return TaskSpec(
            raw_query=user_query,
            domain="news",
            object_type="news_topic",
            target_entity=keyword,
            operation="track_status",
            metric_intent="summary",
            required_slots=["keywords"],
            extracted_slots=extracted_slots,
            confidence=0.76 if keyword else 0.6,
        )

    return TaskSpec(
        raw_query=user_query,
        domain="unknown",
        object_type=None,
        target_entity=None,
        operation="unknown",
        metric_intent="unknown",
        confidence=0.2,
        unsupported_reason="Unable to determine a supported task domain from the query.",
    )


def _contains_any(user_query: str, query: str, keywords: list[str]) -> bool:
    return any(keyword in query or keyword in user_query for keyword in keywords)


def _is_weather_query(user_query: str, query: str) -> bool:
    return _contains_any(user_query, query, WEATHER_KEYWORDS)


def _is_github_query(user_query: str, query: str) -> bool:
    return _contains_any(user_query, query, GITHUB_KEYWORDS)


def _is_f1_query(user_query: str, query: str) -> bool:
    if _is_event_ticket_query(user_query, query):
        return False
    if _contains_any(user_query, query, F1_KEYWORDS):
        return True
    return any(alias in query or alias in user_query for aliases, _ in DRIVER_ALIASES for alias in aliases)


def _is_flight_price_query(user_query: str, query: str) -> bool:
    if _is_event_ticket_query(user_query, query):
        return False
    if _is_shopping_price_query(user_query, query):
        return False
    return _contains_any(user_query, query, FLIGHT_KEYWORDS)


def _is_sports_query(user_query: str, query: str) -> bool:
    return _contains_any(user_query, query, SPORTS_KEYWORDS)


def _is_shopping_price_query(user_query: str, query: str) -> bool:
    return _contains_any(user_query, query, PRICE_KEYWORDS) and _contains_any(user_query, query, SHOPPING_KEYWORDS)


def _is_event_ticket_query(user_query: str, query: str) -> bool:
    return _contains_any(user_query, query, TICKET_KEYWORDS) and _contains_any(user_query, query, PRICE_KEYWORDS) and (
        "f1" in query or "\u8d5b\u4e8b" in user_query or "\u6f14\u51fa" in user_query
    )


def _is_news_query(user_query: str, query: str) -> bool:
    return _contains_any(user_query, query, NEWS_KEYWORDS)


def _extract_weather_location(user_query: str) -> dict[str, object] | None:
    query = user_query.lower()
    for aliases, payload in WEATHER_LOCATIONS:
        if any(alias in query or alias in user_query for alias in aliases):
            return dict(payload)
    return None


def _extract_weather_metric_intent(user_query: str, query: str) -> str:
    if "humidity" in query or "\u6e7f\u5ea6" in user_query:
        return "humidity"
    if "rain" in query or "\u964d\u96e8" in user_query:
        return "precipitation"
    if "forecast" in query or "\u9884\u62a5" in user_query:
        return "weather_forecast"
    return "temperature"


def _extract_language(user_query: str) -> str | None:
    query = user_query.lower()
    for alias, language in LANGUAGE_ALIASES.items():
        if alias in query:
            return language
    return None


def _extract_days(user_query: str) -> int:
    query = user_query.lower()
    if any(token in user_query for token in ("\u4e00\u4e2a\u6708", "30\u5929")) or "month" in query:
        return 30
    if any(token in user_query for token in ("\u4e00\u5468", "7\u5929")) or "week" in query:
        return 7
    return 7


def _extract_limit(user_query: str) -> int:
    match = re.search(r"\btop\s*(\d+)\b", user_query, flags=re.IGNORECASE)
    if match:
        return int(match.group(1))
    match = re.search(r"\b(\d+)\s*(?:repos|repositories|\u4e2a|\u9879)\b", user_query, flags=re.IGNORECASE)
    if match:
        return int(match.group(1))
    return 10


def _extract_driver(user_query: str) -> dict[str, object] | None:
    query = user_query.lower()
    for aliases, payload in DRIVER_ALIASES:
        if any(alias in query or alias in user_query for alias in aliases):
            return dict(payload)
    match = re.search(r"\b(\d{1,2})\b", user_query)
    if match:
        number = int(match.group(1))
        return {"driver_number": number, "driver_name": f"Driver {number}"}
    return None


def _extract_flight_route(user_query: str) -> tuple[str | None, str | None]:
    upper_query = user_query.upper()
    airport_codes = re.findall(r"\b[A-Z]{3}\b", upper_query)
    if len(airport_codes) >= 2:
        return airport_codes[0], airport_codes[1]

    matches: list[tuple[int, str]] = []
    lowered = user_query.lower()
    for alias, code in FLIGHT_CITY_ALIASES.items():
        index = lowered.find(alias.lower())
        if index >= 0:
            matches.append((index, code))

    matches.sort(key=lambda item: item[0])
    ordered_codes: list[str] = []
    for _, code in matches:
        if code not in ordered_codes:
            ordered_codes.append(code)

    if len(ordered_codes) >= 2:
        return ordered_codes[0], ordered_codes[1]
    if len(ordered_codes) == 1:
        return ordered_codes[0], None
    return None, None


def _extract_departure_date(user_query: str) -> str | None:
    match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", user_query)
    return match.group(1) if match else None


def _extract_sports_target(user_query: str, query: str) -> str | None:
    if "nba" in query:
        return "NBA"
    return None


def _extract_commodity(user_query: str, query: str) -> str | None:
    if "bread" in query or "\u9762\u5305" in user_query:
        return "bread"
    return None


def _extract_news_keyword(user_query: str) -> str | None:
    lowered = user_query.lower()
    if "openai" in lowered:
        return "OpenAI"
    match = re.search(r"(?:news|summary|track)\s+([A-Za-z0-9_\-]+)", user_query, flags=re.IGNORECASE)
    if match:
        return match.group(1)
    match = re.search(r"(?:\u65b0\u95fb|\u8ffd\u8e2a|\u5173\u6ce8)\s*([A-Za-z0-9\u4e00-\u9fff_\-]+)", user_query)
    if match:
        return match.group(1)
    return None
