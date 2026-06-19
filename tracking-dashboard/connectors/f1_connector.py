# connectors/f1_connector.py

from datetime import datetime, timezone
import requests

from data_spec import DataSpec, DataFieldSpec


def build_f1_records(laps: list[dict], driver_number: int, session_key: str) -> list[dict]:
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


def build_f1_data_spec(laps: list[dict], driver_number: int, session_key: str) -> dict:
    records = build_f1_records(laps, driver_number, session_key)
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
        ).model_dump()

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
    ).model_dump()


def fetch_f1_laps(source_config: dict) -> dict:
    driver_number = source_config.get("driver_number", 16)
    session_key = source_config.get("session_key", "latest")

    url = "https://api.openf1.org/v1/laps"
    params = {
        "driver_number": driver_number,
        "session_key": session_key
    }

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    laps = response.json()

    recent_laps = laps[-10:] if isinstance(laps, list) else []

    records = build_f1_records(recent_laps, driver_number, session_key)
    errors: list[str] = []
    if not records:
        errors.append("No lap_duration values were available for visualization.")

    return {
        "status": "success",
        "connector": "f1_connector",
        "card_type": "f1_lap_tracker",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "latest_data": {
            "driver_number": driver_number,
            "session_key": session_key,
            "recent_laps": recent_laps,
            "lap_count": len(laps)
        },
        "history_points": [
            {
                "label": str(item.get("lap_number")),
                "metric_name": "lap_duration",
                "metric_value": item.get("lap_duration"),
                "raw_data": item
            }
            for item in recent_laps
            if item.get("lap_duration") is not None
        ],
        "sources": [
            {
                "title": "OpenF1 API",
                "url": "https://openf1.org/"
            }
        ],
        "errors": errors,
        "data_spec": build_f1_data_spec(recent_laps, driver_number, session_key),
    }
