from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import requests


NBA_SCOREBOARD_URL = "https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json"
FIXTURE_PATH = Path(__file__).resolve().parent / "demo_fixtures" / "nba_scoreboard.json"
REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LLMTrackingDashboard/1.0; +https://example.local)",
    "Accept": "application/json,text/plain,*/*",
    "Accept-Language": "en-US,en;q=0.9",
}


def fetch_nba_scoreboard(
    *,
    session: requests.Session | Any | None = None,
    timeout: int = 8,
    allow_live_fetch: bool = True,
    allow_fixture_fallback: bool = True,
) -> dict[str, Any]:
    live_error_reason = "live_json_failed"
    live_error_message = "Live NBA scoreboard fetch failed."

    if allow_live_fetch:
        client = session or requests.Session()
        try:
            response = client.get(
                NBA_SCOREBOARD_URL,
                headers=REQUEST_HEADERS,
                timeout=timeout,
                allow_redirects=True,
                cookies={},
            )
            status_code = int(getattr(response, "status_code", 200))
            if status_code >= 400:
                live_error_reason = "live_json_failed"
                live_error_message = f"Live NBA scoreboard returned HTTP {status_code}."
            else:
                payload = response.json()
                records = _parse_live_games(payload)
                if records:
                    return {
                        "ok": True,
                        "source_type": "live_json",
                        "records": records,
                        "warning": None,
                        "error_reason": None,
                        "source_url": NBA_SCOREBOARD_URL,
                    }
                if _has_explicit_no_games(payload):
                    return {
                        "ok": True,
                        "source_type": "live_json",
                        "records": [],
                        "warning": None,
                        "error_reason": "no_games_today",
                        "source_url": NBA_SCOREBOARD_URL,
                    }
                live_error_message = "Live NBA scoreboard returned no structured games."
        except requests.Timeout:
            live_error_reason = "live_json_failed"
            live_error_message = "Live NBA scoreboard request timed out."
        except requests.RequestException as exc:
            live_error_reason = "live_json_failed"
            live_error_message = f"Live NBA scoreboard request failed: {exc.__class__.__name__}."
        except ValueError:
            live_error_reason = "live_json_failed"
            live_error_message = "Live NBA scoreboard returned invalid JSON."

    if not allow_fixture_fallback:
        return {
            "ok": False,
            "source_type": None,
            "records": [],
            "warning": live_error_message,
            "error_reason": live_error_reason,
            "source_url": NBA_SCOREBOARD_URL,
        }

    fixture = load_nba_scoreboard_fixture()
    if not fixture:
        return {
            "ok": False,
            "source_type": None,
            "records": [],
            "warning": "Demo fallback NBA scoreboard fixture is missing.",
            "error_reason": "demo_fixture_missing",
            "source_url": None,
        }

    return {
        "ok": True,
        "source_type": fixture.get("source_type") or "demo_fallback",
        "records": list(fixture.get("records") or []),
        "warning": fixture.get("warning") or "Demo fallback NBA scoreboard data used because live fetch failed.",
        "error_reason": live_error_reason,
        "source_url": fixture.get("source_url") or "demo://nba_scoreboard",
    }


def load_nba_scoreboard_fixture() -> dict[str, Any] | None:
    if not FIXTURE_PATH.exists():
        return None
    with FIXTURE_PATH.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _parse_live_games(payload: dict[str, Any]) -> list[dict[str, Any]]:
    scoreboard = payload.get("scoreboard") if isinstance(payload, dict) else None
    games = []
    if isinstance(scoreboard, dict):
        games = scoreboard.get("games") or []
    if not games and isinstance(payload, dict):
        games = payload.get("games") or []
    if not isinstance(games, list):
        return []

    records: list[dict[str, Any]] = []
    for game in games:
        if not isinstance(game, dict):
            continue
        home = game.get("homeTeam") or {}
        away = game.get("awayTeam") or {}
        home_name = _team_name(home)
        away_name = _team_name(away)
        if not home_name or not away_name:
            continue
        records.append(
            {
                "game_id": str(game.get("gameId") or game.get("gameCode") or ""),
                "game_date": game.get("gameEt") or game.get("gameDateEst") or game.get("gameDate") or game.get("gameTimeLocal"),
                "status": game.get("gameStatusText") or game.get("gameStatus") or game.get("gameLabel") or "Scheduled",
                "home_team": home_name,
                "away_team": away_name,
                "home_score": _to_int(home.get("score")),
                "away_score": _to_int(away.get("score")),
                "period": _to_int(game.get("period")),
                "game_time_utc": game.get("gameTimeUTC") or game.get("gameTimeLocal"),
                "home_leader": _leader_name(home),
                "away_leader": _leader_name(away),
            }
        )
    return records


def _has_explicit_no_games(payload: dict[str, Any]) -> bool:
    scoreboard = payload.get("scoreboard") if isinstance(payload, dict) else None
    if isinstance(scoreboard, dict) and scoreboard.get("games") == []:
        return True
    return bool(payload.get("games") == [] if isinstance(payload, dict) else False)


def _team_name(team: dict[str, Any]) -> str | None:
    if not isinstance(team, dict):
        return None
    return team.get("teamName") or team.get("teamTricode") or team.get("teamCity")


def _leader_name(team: dict[str, Any]) -> str | None:
    leaders = team.get("leaders")
    if isinstance(leaders, list) and leaders:
        leader = leaders[0] or {}
        return leader.get("name") or leader.get("playerSlug")
    return None


def _to_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
