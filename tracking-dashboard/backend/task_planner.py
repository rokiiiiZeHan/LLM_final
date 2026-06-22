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
    (("shijiazhuang", "\u77f3\u5bb6\u5e84"), {"latitude": 38.0428, "longitude": 114.5149, "location_name": "Shijiazhuang"}),
    (("helsinki", "\u8d6b\u5c14\u8f9b\u57fa"), {"latitude": 60.1699, "longitude": 24.9384, "location_name": "Helsinki"}),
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
    "hainan": "HAK",
    "\u6d77\u5357": "HAK",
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

CONSTRUCTOR_ALIASES = [
    (("ferrari", "法拉利"), {"constructor": "Ferrari"}),
    (("mclaren", "迈凯伦"), {"constructor": "McLaren"}),
    (("mercedes", "梅赛德斯"), {"constructor": "Mercedes"}),
    (("red bull", "redbull", "红牛"), {"constructor": "Red Bull"}),
    (("aston martin", "阿斯顿马丁"), {"constructor": "Aston Martin"}),
]

CONSTRUCTOR_ALIAS_ENTRIES = [
    (("ferrari", "\u6cd5\u62c9\u5229"), {"constructor": "Ferrari"}),
    (("mclaren", "\u8fc8\u51ef\u4f26"), {"constructor": "McLaren"}),
    (
        (
            "mercedes",
            "mercedes-amg",
            "mercedes amg",
            "mercedes team",
            "\u6885\u8d5b\u5fb7\u65af",
            "\u5954\u9a70",
        ),
        {"constructor": "Mercedes"},
    ),
    (("red bull", "redbull", "\u7ea2\u725b"), {"constructor": "Red Bull"}),
    (("aston martin", "\u963f\u65af\u987f\u9a6c\u4e01"), {"constructor": "Aston Martin"}),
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

WEATHER_KEYWORDS = ["weather", "forecast", "temperature", "rain", "humidity", "\u5929\u6c14", "\u9884\u62a5", "\u6e29\u5ea6", "\u964d\u96e8", "\u6e7f\u5ea6"]
GITHUB_KEYWORDS = ["github", "repo", "repository", "repositories", "star", "stars", "trending", "\u4ed3\u5e93", "\u9879\u76ee", "\u70ed\u95e8"]
F1_KEYWORDS = ["f1", "formula 1", "lap", "laps", "ferrari", "constructor", "standing", "standings", "result", "results", "\u5708\u901f", "\u8f66\u624b", "\u6bd4\u8d5b", "\u6cd5\u62c9\u5229", "\u79ef\u5206", "\u6392\u540d", "\u6210\u7ee9"]
FLIGHT_KEYWORDS = ["flight", "airfare", "fare", "\u673a\u7968", "\u822a\u73ed"]
TICKET_KEYWORDS = ["ticket", "tickets", "\u95e8\u7968", "\u7968"]
PRICE_KEYWORDS = ["price", "prices", "pricing", "\u4ef7\u683c", "\u4ef7"]
SPORTS_KEYWORDS = ["nba", "premier league", "epl", "\u7403\u961f", "\u8054\u8d5b"]
SHOPPING_KEYWORDS = ["bread", "\u9762\u5305", "\u5546\u54c1", "\u7269\u4ef7"]
STOCK_KEYWORDS = ["stock", "inventory", "availability", "\u5e93\u5b58", "\u73b0\u8d27"]
RANKING_KEYWORDS = ["rank", "ranking", "position", "standing", "standings", "leaderboard", "\u6392\u540d", "\u699c\u5355"]
POINTS_KEYWORDS = ["points", "score", "\u79ef\u5206", "\u5f97\u5206"]
TREND_KEYWORDS = ["trend", "over time", "history", "historical", "change", "changes", "\u8d8b\u52bf", "\u53d8\u52a8", "\u53d8\u5316", "\u5386\u53f2", "\u66f2\u7ebf"]
TEAM_KEYWORDS = ["team", "constructor", "ferrari", "mclaren", "mercedes", "red bull", "aston martin", "\u8f66\u961f"]
TRACKING_KEYWORDS = ["track", "monitor", "follow", "watch", "alert", "\u8ffd\u8e2a", "\u76d1\u63a7", "\u5173\u6ce8", "\u8bb0\u5f55"]
WEB_PAGE_KEYWORDS = ["page", "web page", "website", "url", "\u7f51\u9875", "\u9875\u9762", "\u94fe\u63a5"]
RESULT_KEYWORDS = ["result", "results", "position", "\u6210\u7ee9", "\u6392\u540d", "\u7ed3\u679c"]
NEWS_KEYWORDS = ["news", "headline", "summary", "\u65b0\u95fb", "\u6458\u8981"]
NON_TRACKING_PATTERNS = [
    "joke",
    "poem",
    "write a poem",
    "tell me a joke",
    "explain entropy",
    "\u7b11\u8bdd",
    "\u5199\u4e00\u9996\u8bd7",
    "\u89e3\u91ca",
]
URL_RE = re.compile(r"(https?://[^\s]+|www\.[^\s]+)", flags=re.IGNORECASE)


def build_task_spec(user_query: str) -> TaskSpec:
    query = user_query.lower()
    extracted_url = _extract_url_candidate(user_query)

    if _is_non_tracking_request(user_query, query):
        return TaskSpec(
            raw_query=user_query,
            domain="unknown",
            object_type=None,
            target_entity=None,
            operation="unknown",
            metric_intent="unknown",
            confidence=0.1,
            unsupported_reason="This request is general chat or writing, not a trackable monitoring task.",
        )

    if _should_route_to_page_monitor(user_query, query, extracted_url):
        return _build_page_monitor_task_spec(user_query, query, extracted_url)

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
        return _build_f1_task_spec(user_query, query)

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
            unsupported_reason="Current connectors do not support league or team tracking without an explicit public page URL.",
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
        unsupported_reason="Unable to determine a supported tracking task from the query.",
    )


def _build_page_monitor_task_spec(user_query: str, query: str, extracted_url: str | None) -> TaskSpec:
    metric_intent = _infer_page_monitor_metric_intent(user_query, query)
    operation = _page_monitor_operation(metric_intent)
    target_entity = _extract_page_monitor_subject(user_query, query)
    candidate_labels = _page_monitor_candidate_labels(metric_intent, target_entity)
    extracted_slots: dict[str, object] = {"candidate_labels": candidate_labels}
    if target_entity:
        extracted_slots["subject_label"] = target_entity
    if extracted_url:
        extracted_slots["url"] = extracted_url

    return TaskSpec(
        raw_query=user_query,
        domain="page_monitor",
        object_type="public_web_page",
        target_entity=target_entity,
        operation=operation,
        metric_intent=metric_intent,
        required_slots=["url"],
        extracted_slots=extracted_slots,
        confidence=0.86 if extracted_url else 0.74,
    )


def _build_f1_task_spec(user_query: str, query: str) -> TaskSpec:
    driver = _extract_driver(user_query)
    constructor = _extract_constructor_name(user_query, query)
    mentions_points = _contains_any(user_query, query, POINTS_KEYWORDS) or "season" in query or "\u672c\u8d5b\u5b63" in user_query
    mentions_result = _contains_any(user_query, query, RESULT_KEYWORDS) or "latest race" in query or "\u4e0a\u4e00\u573a" in user_query
    mentions_trend = _contains_any(user_query, query, TREND_KEYWORDS)

    if mentions_result and not driver and not constructor:
        return TaskSpec(
            raw_query=user_query,
            domain="f1",
            object_type="f1_race",
            target_entity="latest_race",
            operation="track_result",
            metric_intent="race_results",
            required_slots=[],
            extracted_slots={"metric_intent": "race_results"},
            confidence=0.84,
        )

    if mentions_points and constructor:
        metric_intent = "constructor_points_trend" if mentions_trend else "constructor_points"
        return TaskSpec(
            raw_query=user_query,
            domain="f1",
            object_type="f1_constructor",
            target_entity=constructor,
            operation="track_trend" if mentions_trend else "track_standing",
            metric_intent=metric_intent,
            required_slots=["constructor"],
            extracted_slots={"constructor": constructor, "metric_intent": metric_intent},
            confidence=0.88,
        )

    if mentions_points:
        extracted_slots = dict(driver or {})
        metric_intent = "driver_points_trend" if mentions_trend else "driver_points"
        extracted_slots["metric_intent"] = metric_intent
        return TaskSpec(
            raw_query=user_query,
            domain="f1",
            object_type="f1_driver",
            target_entity=driver.get("driver_name") if driver else None,
            operation="track_trend" if mentions_trend else "track_standing",
            metric_intent=metric_intent,
            required_slots=["driver_number"],
            extracted_slots=extracted_slots,
            confidence=0.86 if driver else 0.72,
        )

    extracted_slots = dict(driver or {})
    extracted_slots["metric_intent"] = "lap_duration"
    if driver:
        extracted_slots.setdefault("session_key", "latest")
    return TaskSpec(
        raw_query=user_query,
        domain="f1",
        object_type="f1_driver",
        target_entity=driver.get("driver_name") if driver else None,
        operation="track_performance",
        metric_intent="lap_duration",
        time_scope="recent",
        required_slots=["driver_number"],
        extracted_slots=extracted_slots,
        confidence=0.86 if driver else 0.72,
    )


def _contains_any(user_query: str, query: str, keywords: list[str]) -> bool:
    return any(keyword in query or keyword in user_query for keyword in keywords)


def _is_non_tracking_request(user_query: str, query: str) -> bool:
    return any(pattern in query or pattern in user_query for pattern in NON_TRACKING_PATTERNS)


def _is_weather_query(user_query: str, query: str) -> bool:
    return _contains_any(user_query, query, WEATHER_KEYWORDS)


def _is_github_query(user_query: str, query: str) -> bool:
    return _contains_any(user_query, query, GITHUB_KEYWORDS)


def _is_f1_query(user_query: str, query: str) -> bool:
    if _is_event_ticket_query(user_query, query):
        return False
    if _contains_any(user_query, query, F1_KEYWORDS):
        return True
    if any(alias in query or alias in user_query for aliases, _ in DRIVER_ALIASES for alias in aliases):
        return True
    return any(alias in query or alias in user_query for aliases, _ in CONSTRUCTOR_ALIAS_ENTRIES for alias in aliases)


def _is_flight_price_query(user_query: str, query: str) -> bool:
    if _is_event_ticket_query(user_query, query):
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


def _should_route_to_page_monitor(user_query: str, query: str, extracted_url: str | None) -> bool:
    if _is_event_ticket_query(user_query, query):
        return False
    if _is_shopping_price_query(user_query, query):
        return True
    if _is_nba_score_page_query(user_query, query):
        return True
    if extracted_url and (_contains_any(user_query, query, WEB_PAGE_KEYWORDS) or _contains_any(user_query, query, TRACKING_KEYWORDS)):
        if _contains_any(user_query, query, STOCK_KEYWORDS + RANKING_KEYWORDS + POINTS_KEYWORDS + PRICE_KEYWORDS + SPORTS_KEYWORDS):
            return True
    return False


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
    if "forecast" in query or "\u9884\u62a5" in user_query or "\u672a\u6765" in user_query:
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
    explicit_number_patterns = [
        r"#\s*(\d{1,2})\b",
        r"\bdriver\s+number\s+(\d{1,2})\b",
        r"\bdriver\s+(\d{1,2})\b",
        r"\bcar\s+(\d{1,2})\b",
        r"\bnumber\s+(\d{1,2})\b",
    ]
    for pattern in explicit_number_patterns:
        match = re.search(pattern, user_query, flags=re.IGNORECASE)
        if match:
            number = int(match.group(1))
            return {"driver_number": number, "driver_name": f"Driver {number}"}
    return None


def _extract_constructor_name(user_query: str, query: str) -> str | None:
    for aliases, payload in CONSTRUCTOR_ALIAS_ENTRIES:
        if any(alias in query or alias in user_query for alias in aliases):
            return payload["constructor"]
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


def _extract_url_candidate(user_query: str) -> str | None:
    match = URL_RE.search(user_query)
    return match.group(1) if match else None


def _infer_page_monitor_metric_intent(user_query: str, query: str) -> str:
    if "nba" in query and any(token in query or token in user_query for token in ("score", "scores", "scoreboard", "\u6bd4\u5206")):
        return "score"
    if "nba" in query and _contains_any(user_query, query, POINTS_KEYWORDS):
        return "points"
    if _contains_any(user_query, query, PRICE_KEYWORDS):
        return "price"
    if _contains_any(user_query, query, STOCK_KEYWORDS):
        return "status"
    if _contains_any(user_query, query, POINTS_KEYWORDS):
        return "points"
    if _contains_any(user_query, query, RANKING_KEYWORDS):
        return "ranking"
    return "number"


def _page_monitor_operation(metric_intent: str) -> str:
    if metric_intent == "price":
        return "track_price"
    if metric_intent == "ranking":
        return "track_ranking"
    return "track_status"


def _extract_page_monitor_subject(user_query: str, query: str) -> str | None:
    if "bread" in query or "\u9762\u5305" in user_query:
        return "bread"
    if "nba" in query:
        return "NBA Games"
    if "stock" in query or "inventory" in query:
        return "stock status"
    if "rank" in query or "ranking" in query:
        return "ranking"
    return None


def _page_monitor_candidate_labels(metric_intent: str, subject: str | None) -> list[str]:
    labels: list[str] = []
    if metric_intent == "price":
        labels.extend(["price", "fare", "cost", "amount"])
    elif metric_intent == "status":
        labels.extend(["status", "stock", "inventory", "availability"])
    elif metric_intent == "ranking":
        labels.extend(["rank", "ranking", "position"])
    elif metric_intent in {"points", "score"}:
        labels.extend(["points", "score", "games", "homeTeam.score", "awayTeam.score"])
    else:
        labels.extend(["value", "number"])
    if subject:
        labels.append(subject)
    deduped: list[str] = []
    for label in labels:
        if label not in deduped:
            deduped.append(label)
    return deduped


def _is_nba_score_page_query(user_query: str, query: str) -> bool:
    mentions_nba = "nba" in query
    mentions_scoreboard = any(
        token in query or token in user_query
        for token in ("game", "games", "score", "scores", "scoreboard", "\u6bd4\u5206", "\u8d5b\u7a0b")
    )
    mentions_tracking = _contains_any(user_query, query, TRACKING_KEYWORDS)
    return mentions_nba and mentions_scoreboard and mentions_tracking
