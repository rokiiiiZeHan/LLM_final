from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlparse

from nba_scoreboard_source import fetch_nba_scoreboard, load_nba_scoreboard_fixture


NBA_NOISE_PATH_TOKENS = {
    "hidescorestrip",
    "enabled",
    "ngenabled",
    "numextradays",
    "numlogosdisplayed",
    "yearfrom",
    "yearto",
    "typeid",
    "keydates",
    "defaultdateoverride",
    "clientconfigsettings",
    "cmssitesettings",
    "features",
    "constants",
    "global",
    "settings",
}
SCRIPT_ASSIGNMENT_MARKERS = ("window.__INITIAL_STATE__", "window.__DATA__", "__INITIAL_STATE__", "__DATA__")


def detect_site_profile(url: str | None, html: str) -> str | None:
    parsed = urlparse(url or "")
    hostname = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()

    if hostname.endswith("nba.com") and "/games" in path:
        return "nba_games"
    return None


def extract_profile_candidates(
    profile: str,
    url: str,
    html: str,
    target_metric: str,
    candidate_labels: list[str],
) -> list[dict[str, Any]]:
    if profile == "nba_games":
        return _extract_nba_games_candidates(url, html, target_metric, candidate_labels)
    return []


def should_filter_profile_noise(profile: str | None, key: str, path: str) -> bool:
    if profile != "nba_games":
        return False
    lowered = f"{key} {path}".lower()
    return any(token in lowered for token in NBA_NOISE_PATH_TOKENS)


def _extract_nba_games_candidates(
    url: str,
    html: str,
    target_metric: str,
    candidate_labels: list[str],
) -> list[dict[str, Any]]:
    live_payload = fetch_nba_scoreboard(allow_fixture_fallback=False)
    if live_payload.get("ok"):
        return _build_nba_score_candidates(
            list(live_payload.get("records") or []),
            source_type=str(live_payload.get("source_type") or "live_json"),
            warning=live_payload.get("warning"),
            error_reason=live_payload.get("error_reason"),
            context_label="NBA scoreboard live JSON",
        )

    games = _extract_nba_games_records(url, html) if html else []
    if games:
        return _build_nba_score_candidates(
            games,
            source_type="verified",
            warning=None,
            error_reason=None,
            context_label="NBA scoreboard embedded data",
        )

    fixture = load_nba_scoreboard_fixture()
    if fixture:
        return _build_nba_score_candidates(
            list(fixture.get("records") or []),
            source_type=str(fixture.get("source_type") or "demo_fallback"),
            warning=fixture.get("warning") or live_payload.get("warning"),
            error_reason=live_payload.get("error_reason") or "live_json_failed",
            context_label="NBA scoreboard demo fallback",
        )
    return []

def _build_nba_score_candidates(
    games: list[dict[str, Any]],
    *,
    source_type: str,
    warning: str | None,
    error_reason: str | None,
    context_label: str,
) -> list[dict[str, Any]]:
    game_count = len(games)
    summary = "No games scheduled today" if not games else _score_summary(games[0])
    candidates: list[dict[str, Any]] = [
        {
            "id": "field_daily_game_scores",
            "label": "Daily game scores",
            "value": summary,
            "normalized_value": game_count,
            "metric_type": "record_list",
            "unit": None,
            "context": context_label if not games else f"{context_label} | {summary}",
            "selector_hint": "site_profile:nba_games",
            "confidence": 0.99,
            "source": "site_profile:nba_games",
            "source_type": source_type,
            "warning": warning,
            "error_reason": "no_games_today" if not games else error_reason,
            "records": games,
        },
        {
            "id": "field_game_count",
            "label": "Game count",
            "value": str(game_count),
            "normalized_value": game_count,
            "metric_type": "number",
            "unit": None,
            "context": f"{context_label} | Total games discovered",
            "selector_hint": "site_profile:nba_games",
            "confidence": 0.93,
            "source": "site_profile:nba_games",
            "source_type": source_type,
            "warning": warning,
            "error_reason": error_reason,
        },
    ]

    if not games:
        return candidates

    first = games[0]
    candidates.extend(
        [
            {
                "id": "field_game_status",
                "label": "Game status",
                "value": first.get("status"),
                "normalized_value": first.get("status"),
                "metric_type": "status",
                "unit": None,
                "context": f"{first.get('away_team')} at {first.get('home_team')} | {first.get('status')}",
                "selector_hint": "site_profile:nba_games",
                "confidence": 0.92,
                "source": "site_profile:nba_games",
                "source_type": source_type,
                "warning": warning,
                "error_reason": error_reason,
            },
            {
                "id": "field_home_team_score",
                "label": "Home team score",
                "value": str(first.get("home_score")),
                "normalized_value": first.get("home_score"),
                "metric_type": "number",
                "unit": None,
                "context": f"{first.get('home_team')} score from latest visible game",
                "selector_hint": "site_profile:nba_games",
                "confidence": 0.9,
                "source": "site_profile:nba_games",
                "source_type": source_type,
                "warning": warning,
                "error_reason": error_reason,
            },
            {
                "id": "field_away_team_score",
                "label": "Away team score",
                "value": str(first.get("away_score")),
                "normalized_value": first.get("away_score"),
                "metric_type": "number",
                "unit": None,
                "context": f"{first.get('away_team')} score from latest visible game",
                "selector_hint": "site_profile:nba_games",
                "confidence": 0.9,
                "source": "site_profile:nba_games",
                "source_type": source_type,
                "warning": warning,
                "error_reason": error_reason,
            },
        ]
    )

    return sorted(candidates, key=lambda item: float(item.get("confidence", 0.0)), reverse=True)


def _extract_nba_games_records(url: str, html: str) -> list[dict[str, Any]]:
    next_data = _extract_next_data_json(html)
    if next_data is None:
        return []

    page_props = ((next_data.get("props") or {}).get("pageProps") or {})
    raw_games = page_props.get("games") or page_props.get("gameCardFeed") or []
    if not isinstance(raw_games, list):
        return []

    records: list[dict[str, Any]] = []
    for item in raw_games[:20]:
        home = item.get("homeTeam") or {}
        away = item.get("awayTeam") or {}
        game_link = _absolute_nba_url(url, item.get("gameUrl") or item.get("gameUrlCode"))
        box_score_link = _absolute_nba_url(url, item.get("boxScoreUrl"))
        status = item.get("gameStatusText") or item.get("gameStatus") or item.get("gameLabel") or "Scheduled"
        record = {
            "date": item.get("gameEt") or item.get("gameDate") or item.get("gameDateTimeEst"),
            "status": status,
            "home_team": home.get("teamName") or home.get("teamTricode") or home.get("teamCity"),
            "away_team": away.get("teamName") or away.get("teamTricode") or away.get("teamCity"),
            "home_score": _maybe_int(home.get("score")),
            "away_score": _maybe_int(away.get("score")),
            "game_link": game_link,
            "box_score_link": box_score_link,
        }
        if not record["home_team"] or not record["away_team"]:
            continue
        records.append(record)
    return records


def _extract_next_data_json(html: str) -> dict[str, Any] | None:
    match = re.search(
        r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>\s*(\{.*?\})\s*</script>',
        html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            return None

    for marker in SCRIPT_ASSIGNMENT_MARKERS:
        extracted = _extract_assigned_json(html, marker)
        if extracted is not None:
            return extracted
    return None


def _extract_assigned_json(text: str, marker: str) -> dict[str, Any] | None:
    marker_index = text.find(marker)
    if marker_index < 0:
        return None
    equals_index = text.find("=", marker_index)
    if equals_index < 0:
        return None

    start_index = -1
    for index in range(equals_index + 1, len(text)):
        if text[index] in "{[":
            start_index = index
            break
    if start_index < 0:
        return None

    payload = _extract_balanced_json(text, start_index)
    if payload is None:
        return None
    try:
        parsed = json.loads(payload)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _extract_balanced_json(text: str, start_index: int) -> str | None:
    opening = text[start_index]
    closing = "}" if opening == "{" else "]"
    depth = 0
    in_string = False
    escape = False

    for index in range(start_index, len(text)):
        char = text[index]
        if escape:
            escape = False
            continue
        if char == "\\":
            escape = True
            continue
        if char == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return text[start_index : index + 1]
    return None


def _absolute_nba_url(base_url: str, path_or_code: Any) -> str | None:
    if not path_or_code:
        return None
    value = str(path_or_code).strip()
    if not value:
        return None
    if value.startswith("http://") or value.startswith("https://"):
        return value
    if value.startswith("/"):
        return f"https://www.nba.com{value}"
    if "/" not in value:
        return f"https://www.nba.com/game/{value}"
    return f"https://www.nba.com/{value.lstrip('/')}"


def _maybe_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _score_summary(record: dict[str, Any]) -> str:
    away = record.get("away_team") or "Away"
    home = record.get("home_team") or "Home"
    away_score = record.get("away_score")
    home_score = record.get("home_score")
    status = record.get("status") or "Scheduled"
    if away_score is not None and home_score is not None:
        return f"{away} {away_score} - {home} {home_score} | {status}"
    return f"{away} vs {home} | {status}"
