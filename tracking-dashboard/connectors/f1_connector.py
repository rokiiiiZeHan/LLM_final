from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from data_spec import DataFieldSpec, DataSpec


FIXTURE_DIR = Path(__file__).resolve().parents[1] / "backend" / "demo_fixtures"
OPENF1_LAPS_URL = "https://api.openf1.org/v1/laps"
F1_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LLMTrackingDashboard/1.0; +https://example.local)",
    "Accept": "application/json,text/plain,*/*",
    "Accept-Language": "en-US,en;q=0.9",
}
DRIVER_STANDINGS_URL = "https://api.jolpi.ca/ergast/f1/current/driverstandings.json"
CONSTRUCTOR_STANDINGS_URL = "https://api.jolpi.ca/ergast/f1/current/constructorstandings.json"
RACE_RESULTS_URL = "https://api.jolpi.ca/ergast/f1/current/last/results.json"


def fetch_f1_laps(source_config: dict) -> dict:
    metric_intent = str(source_config.get("metric_intent") or "lap_duration").strip().lower()
    if metric_intent in {"driver_points", "driver_standings"}:
        return _fetch_driver_standings(source_config)
    if metric_intent in {"constructor_points", "constructor_standings"}:
        return _fetch_constructor_standings(source_config)
    if metric_intent == "race_results":
        return _fetch_race_results(source_config)
    return _fetch_recent_laps(source_config)


def _fetch_recent_laps(source_config: dict) -> dict:
    driver_number = source_config.get("driver_number", 16)
    session_key = source_config.get("session_key", "latest")

    response = requests.get(
        OPENF1_LAPS_URL,
        params={"driver_number": driver_number, "session_key": session_key},
        timeout=10,
        headers=F1_HEADERS,
    )
    response.raise_for_status()
    laps = response.json()
    recent_laps = laps[-10:] if isinstance(laps, list) else []
    records = _build_lap_records(recent_laps, driver_number, session_key)
    errors: list[str] = []
    if not records:
        errors.append("No lap_duration values were available for visualization.")

    return {
        "status": "success",
        "connector": "f1_connector",
        "card_type": "f1_lap_tracker",
        "fetched_at": _now_iso(),
        "latest_data": {
            "driver_number": driver_number,
            "session_key": session_key,
            "recent_laps": recent_laps,
            "lap_count": len(laps) if isinstance(laps, list) else 0,
            "metric_intent": "lap_duration",
            "source_type": "live",
        },
        "history_points": [
            {
                "label": str(item.get("lap_number")),
                "metric_name": "lap_duration",
                "metric_value": item.get("lap_duration"),
                "raw_data": item,
            }
            for item in recent_laps
            if item.get("lap_duration") is not None
        ],
        "sources": [{"title": "OpenF1 API", "url": "https://openf1.org/"}],
        "errors": errors,
        "warnings": [],
        "data_spec": _build_lap_data_spec(recent_laps, driver_number, session_key).model_dump(),
    }


def _fetch_driver_standings(source_config: dict) -> dict:
    live_payload = _try_live_driver_standings()
    warnings = list(live_payload.get("warnings") or [])
    records = list(live_payload.get("records") or [])
    season = live_payload.get("season")
    source_type = str(live_payload.get("source_type") or "live")
    source_url = live_payload.get("source_url") or DRIVER_STANDINGS_URL
    source_title = live_payload.get("source_title") or "F1 driver standings"

    if not records:
        fixture = _load_fixture("f1_driver_standings.json")
        records = list(fixture.get("records") or [])
        season = fixture.get("season")
        source_type = str(fixture.get("source_type") or "demo_fallback")
        source_url = "demo://f1_driver_standings"
        source_title = "F1 driver standings demo fixture"
        if fixture.get("warning"):
            warnings.append(str(fixture["warning"]))

    selected, selection_warnings = _select_driver_record(records, source_config)
    warnings.extend(selection_warnings)
    latest_data = {
        "metric_intent": "driver_points",
        "driver_name": selected.get("driver_name") if selected else source_config.get("driver_name"),
        "driver_number": selected.get("driver_number") if selected else source_config.get("driver_number"),
        "team": selected.get("team") if selected else None,
        "current_rank": selected.get("rank") if selected else None,
        "current_points": selected.get("points") if selected else None,
        "points": selected.get("points") if selected else None,
        "season": season,
        "source_type": source_type,
        "warning": warnings[0] if warnings else None,
    }
    return {
        "status": "success",
        "connector": "f1_connector",
        "card_type": "f1_driver_standings",
        "fetched_at": _now_iso(),
        "latest_data": latest_data,
        "history_points": _ranking_history_points(records, name_key="driver_name"),
        "sources": [{"title": source_title, "url": source_url}],
        "errors": [],
        "warnings": warnings,
        "data_spec": _build_driver_standings_data_spec(records, season=season, summary_record=selected).model_dump(),
    }


def _fetch_constructor_standings(source_config: dict) -> dict:
    live_payload = _try_live_constructor_standings()
    warnings = list(live_payload.get("warnings") or [])
    records = list(live_payload.get("records") or [])
    season = live_payload.get("season")
    source_type = str(live_payload.get("source_type") or "live")
    source_url = live_payload.get("source_url") or CONSTRUCTOR_STANDINGS_URL
    source_title = live_payload.get("source_title") or "F1 constructor standings"

    if not records:
        fixture = _load_fixture("f1_constructor_standings.json")
        records = list(fixture.get("records") or [])
        season = fixture.get("season")
        source_type = str(fixture.get("source_type") or "demo_fallback")
        source_url = "demo://f1_constructor_standings"
        source_title = "F1 constructor standings demo fixture"
        if fixture.get("warning"):
            warnings.append(str(fixture["warning"]))

    selected, selection_warnings = _select_constructor_record(records, source_config)
    warnings.extend(selection_warnings)
    latest_data = {
        "metric_intent": "constructor_points",
        "constructor": selected.get("constructor") if selected else source_config.get("constructor"),
        "current_rank": selected.get("rank") if selected else None,
        "current_points": selected.get("points") if selected else None,
        "points": selected.get("points") if selected else None,
        "season": season,
        "source_type": source_type,
        "warning": warnings[0] if warnings else None,
    }
    return {
        "status": "success",
        "connector": "f1_connector",
        "card_type": "f1_constructor_standings",
        "fetched_at": _now_iso(),
        "latest_data": latest_data,
        "history_points": _ranking_history_points(records, name_key="constructor"),
        "sources": [{"title": source_title, "url": source_url}],
        "errors": [],
        "warnings": warnings,
        "data_spec": _build_constructor_standings_data_spec(records, season=season, summary_record=selected).model_dump(),
    }


def _fetch_race_results(source_config: dict) -> dict:
    live_payload = _try_live_race_results()
    warnings = list(live_payload.get("warnings") or [])
    records = list(live_payload.get("records") or [])
    race_name = live_payload.get("race_name")
    race_date = live_payload.get("race_date")
    source_type = str(live_payload.get("source_type") or "live")
    source_url = live_payload.get("source_url") or RACE_RESULTS_URL
    source_title = live_payload.get("source_title") or "F1 race results"

    if not records:
        fixture = _load_fixture("f1_race_results.json")
        records = list(fixture.get("records") or [])
        race_name = fixture.get("race_name")
        race_date = fixture.get("race_date")
        source_type = str(fixture.get("source_type") or "demo_fallback")
        source_url = "demo://f1_race_results"
        source_title = "F1 race results demo fixture"
        if fixture.get("warning"):
            warnings.append(str(fixture["warning"]))

    selected = records[0] if records else None
    latest_data = {
        "metric_intent": "race_results",
        "race_name": race_name,
        "winner": selected.get("driver_name") if selected else None,
        "winning_points": selected.get("points") if selected else None,
        "source_type": source_type,
        "warning": warnings[0] if warnings else None,
    }
    return {
        "status": "success",
        "connector": "f1_connector",
        "card_type": "f1_race_results",
        "fetched_at": _now_iso(),
        "latest_data": latest_data,
        "history_points": _ranking_history_points(records, name_key="driver_name", metric_name="points"),
        "sources": [{"title": source_title, "url": source_url}],
        "errors": [],
        "warnings": warnings,
        "data_spec": _build_race_results_data_spec(
            records,
            race_name=race_name,
            race_date=race_date,
            summary_record=selected,
        ).model_dump(),
    }


def _try_live_driver_standings() -> dict[str, Any]:
    try:
        payload = _fetch_json(DRIVER_STANDINGS_URL)
        season, records = _parse_driver_standings(payload)
        if records:
            return {
                "records": records,
                "season": season,
                "source_type": "live",
                "source_url": DRIVER_STANDINGS_URL,
                "source_title": "F1 driver standings live feed",
                "warnings": [],
            }
    except Exception:
        pass
    return {"records": [], "warnings": []}


def _try_live_constructor_standings() -> dict[str, Any]:
    try:
        payload = _fetch_json(CONSTRUCTOR_STANDINGS_URL)
        season, records = _parse_constructor_standings(payload)
        if records:
            return {
                "records": records,
                "season": season,
                "source_type": "live",
                "source_url": CONSTRUCTOR_STANDINGS_URL,
                "source_title": "F1 constructor standings live feed",
                "warnings": [],
            }
    except Exception:
        pass
    return {"records": [], "warnings": []}


def _try_live_race_results() -> dict[str, Any]:
    try:
        payload = _fetch_json(RACE_RESULTS_URL)
        race_name, race_date, records = _parse_race_results(payload)
        if records:
            return {
                "records": records,
                "race_name": race_name,
                "race_date": race_date,
                "source_type": "live",
                "source_url": RACE_RESULTS_URL,
                "source_title": "F1 race results live feed",
                "warnings": [],
            }
    except Exception:
        pass
    return {"records": [], "warnings": []}


def _fetch_json(url: str) -> dict[str, Any]:
    response = requests.get(url, timeout=8, headers=F1_HEADERS)
    response.raise_for_status()
    return response.json()


def _parse_driver_standings(payload: dict[str, Any]) -> tuple[str | None, list[dict[str, Any]]]:
    mr_data = payload.get("MRData") or {}
    standings_table = mr_data.get("StandingsTable") or {}
    standings_lists = standings_table.get("StandingsLists") or []
    if not standings_lists:
        return None, []

    season = standings_table.get("season") or standings_lists[0].get("season")
    parsed: list[dict[str, Any]] = []
    for item in standings_lists[0].get("DriverStandings") or []:
        driver = item.get("Driver") or {}
        constructors = item.get("Constructors") or []
        constructor = constructors[0].get("name") if constructors else None
        parsed.append(
            {
                "rank": _to_int(item.get("position")),
                "driver_name": " ".join(part for part in [driver.get("givenName"), driver.get("familyName")] if part),
                "driver_number": _to_int(driver.get("permanentNumber") or driver.get("driverNumber")),
                "team": constructor,
                "points": _to_int(item.get("points")),
            }
        )
    return season, [item for item in parsed if item.get("driver_name")]


def _parse_constructor_standings(payload: dict[str, Any]) -> tuple[str | None, list[dict[str, Any]]]:
    mr_data = payload.get("MRData") or {}
    standings_table = mr_data.get("StandingsTable") or {}
    standings_lists = standings_table.get("StandingsLists") or []
    if not standings_lists:
        return None, []

    season = standings_table.get("season") or standings_lists[0].get("season")
    parsed: list[dict[str, Any]] = []
    for item in standings_lists[0].get("ConstructorStandings") or []:
        constructor = item.get("Constructor") or {}
        parsed.append(
            {
                "rank": _to_int(item.get("position")),
                "constructor": constructor.get("name"),
                "points": _to_int(item.get("points")),
            }
        )
    return season, [item for item in parsed if item.get("constructor")]


def _parse_race_results(payload: dict[str, Any]) -> tuple[str | None, str | None, list[dict[str, Any]]]:
    mr_data = payload.get("MRData") or {}
    race_table = mr_data.get("RaceTable") or {}
    races = race_table.get("Races") or []
    if not races:
        return None, None, []

    race = races[0]
    parsed: list[dict[str, Any]] = []
    for item in race.get("Results") or []:
        driver = item.get("Driver") or {}
        constructor = item.get("Constructor") or {}
        parsed.append(
            {
                "position": _to_int(item.get("position")),
                "driver_name": " ".join(part for part in [driver.get("givenName"), driver.get("familyName")] if part),
                "team": constructor.get("name"),
                "time": ((item.get("Time") or {}).get("time")) or item.get("status"),
                "points": _to_int(item.get("points")),
            }
        )
    return race.get("raceName"), race.get("date"), [item for item in parsed if item.get("driver_name")]


def _select_driver_record(records: list[dict[str, Any]], source_config: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    if not records:
        return None, []

    driver_name = source_config.get("driver_name")
    driver_number = source_config.get("driver_number")

    if driver_name:
        selected = _find_named_record(records, driver_name, key="driver_name")
        if selected is not None:
            return selected, []
    if driver_number not in (None, ""):
        for item in records:
            if str(item.get("driver_number")) == str(driver_number):
                return item, []
    if driver_name or driver_number not in (None, ""):
        return records[0], ["target_entity_not_found_in_records"]
    return records[0], []


def _select_constructor_record(records: list[dict[str, Any]], source_config: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    if not records:
        return None, []

    constructor = source_config.get("constructor") or source_config.get("constructor_name")
    if constructor:
        selected = _find_named_record(records, constructor, key="constructor")
        if selected is not None:
            return selected, []
        return records[0], ["target_entity_not_found_in_records"]
    return records[0], []


def _build_lap_records(laps: list[dict], driver_number: int, session_key: str) -> list[dict]:
    records: list[dict] = []
    for item in laps:
        lap_duration = item.get("lap_duration")
        if lap_duration is None:
            continue
        records.append(
            {
                "lap_number": item.get("lap_number"),
                "lap_duration": lap_duration,
                "driver_number": item.get("driver_number", driver_number),
                "session_key": item.get("session_key", session_key),
            }
        )
    return records


def _build_lap_data_spec(laps: list[dict], driver_number: int, session_key: str) -> DataSpec:
    records = _build_lap_records(laps, driver_number, session_key)
    if not records:
        return DataSpec(
            data_kind="table",
            title="F1 Lap Data",
            description="No lap_duration values were available for charting.",
            records=[],
            fields=[
                DataFieldSpec(key="lap_number", label="Lap", role="identifier", type="number", importance=1, sortable=True),
                DataFieldSpec(key="driver_number", label="Driver Number", role="entity", type="number", importance=2, sortable=True),
                DataFieldSpec(key="session_key", label="Session", role="identifier", type="string", importance=3),
            ],
            primary_entity_key="driver_number",
            time_key="lap_number",
        )

    return DataSpec(
        data_kind="time_series",
        title="F1 Lap Duration",
        description="Recent lap duration values for the selected driver.",
        records=records,
        fields=[
            DataFieldSpec(key="lap_number", label="Lap Number", role="time", type="number", importance=1, sortable=True),
            DataFieldSpec(key="lap_duration", label="Lap Duration", role="measure", type="number", unit="seconds", importance=1, sortable=True),
            DataFieldSpec(key="driver_number", label="Driver Number", role="entity", type="number", importance=2, sortable=True),
            DataFieldSpec(key="session_key", label="Session", role="identifier", type="string", importance=3),
        ],
        primary_entity_key="driver_number",
        primary_measure_key="lap_duration",
        time_key="lap_number",
    )


def _build_driver_standings_data_spec(
    records: list[dict],
    *,
    season: str | None,
    summary_record: dict[str, Any] | None,
) -> DataSpec:
    return DataSpec(
        data_kind="ranking",
        title="F1 Driver Standings",
        description=f"Driver standings for season {season}." if season else "Driver standings.",
        records=records,
        summary_record=summary_record,
        fields=[
            DataFieldSpec(key="rank", label="Rank", role="measure", type="number", importance=1, sortable=True, default_sort="asc"),
            DataFieldSpec(key="driver_name", label="Driver", role="entity", type="text", importance=1),
            DataFieldSpec(key="team", label="Team", role="category", type="text", importance=2),
            DataFieldSpec(key="points", label="Points", role="measure", type="number", importance=1, sortable=True),
            DataFieldSpec(key="driver_number", label="Number", role="identifier", type="number", importance=3, sortable=True),
        ],
        primary_entity_key="driver_name",
        primary_measure_key="points",
    )


def _build_constructor_standings_data_spec(
    records: list[dict],
    *,
    season: str | None,
    summary_record: dict[str, Any] | None,
) -> DataSpec:
    return DataSpec(
        data_kind="ranking",
        title="F1 Constructor Standings",
        description=f"Constructor standings for season {season}." if season else "Constructor standings.",
        records=records,
        summary_record=summary_record,
        fields=[
            DataFieldSpec(key="rank", label="Rank", role="measure", type="number", importance=1, sortable=True, default_sort="asc"),
            DataFieldSpec(key="constructor", label="Constructor", role="entity", type="text", importance=1),
            DataFieldSpec(key="points", label="Points", role="measure", type="number", importance=1, sortable=True),
        ],
        primary_entity_key="constructor",
        primary_measure_key="points",
    )


def _build_race_results_data_spec(
    records: list[dict],
    *,
    race_name: str | None,
    race_date: str | None,
    summary_record: dict[str, Any] | None,
) -> DataSpec:
    description = race_name or "Latest race results."
    if race_date:
        description = f"{description} ({race_date})"
    return DataSpec(
        data_kind="ranking",
        title=race_name or "F1 Race Results",
        description=description,
        records=records,
        summary_record=summary_record,
        fields=[
            DataFieldSpec(key="position", label="Position", role="measure", type="number", importance=1, sortable=True, default_sort="asc"),
            DataFieldSpec(key="driver_name", label="Driver", role="entity", type="text", importance=1),
            DataFieldSpec(key="team", label="Team", role="category", type="text", importance=2),
            DataFieldSpec(key="time", label="Time", role="text", type="text", importance=2),
            DataFieldSpec(key="points", label="Points", role="measure", type="number", importance=1, sortable=True),
        ],
        primary_entity_key="driver_name",
        primary_measure_key="points",
    )


def _ranking_history_points(records: list[dict], *, name_key: str, metric_name: str = "points") -> list[dict]:
    points: list[dict] = []
    for item in records:
        value = item.get(metric_name)
        if not isinstance(value, (int, float)):
            continue
        points.append(
            {
                "label": str(item.get(name_key) or item.get("rank") or ""),
                "metric_name": metric_name,
                "metric_value": float(value),
                "raw_data": item,
            }
        )
    return points


def _find_named_record(records: list[dict], target: str | None, *, key: str) -> dict | None:
    if not target:
        return None
    needle = _normalize_text(target)
    for item in records:
        if _normalize_text(item.get(key)) == needle:
            return item
    return None


def _normalize_text(value: Any) -> str:
    return str(value or "").strip().lower()


def _load_fixture(name: str) -> dict:
    path = FIXTURE_DIR / name
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _to_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return None


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
