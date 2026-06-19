# connectors/weather_connector.py

from datetime import datetime, timezone
import requests

from data_spec import DataSpec, DataFieldSpec


def build_weather_records(daily: dict) -> list[dict]:
    records: list[dict] = []
    for date, temp_max, temp_min, precipitation in zip(
        daily.get("time", []),
        daily.get("temperature_2m_max", []),
        daily.get("temperature_2m_min", []),
        daily.get("precipitation_sum", []),
    ):
        records.append(
            {
                "date": date,
                "temperature_2m_max": temp_max,
                "temperature_2m_min": temp_min,
                "precipitation_sum": precipitation,
            }
        )
    return records


def build_weather_data_spec(daily: dict) -> dict:
    records = build_weather_records(daily)
    return DataSpec(
        data_kind="time_series",
        title="Weather Forecast",
        description="Daily forecast values for the selected location.",
        records=records,
        fields=[
            DataFieldSpec(key="date", label="Date", role="time", type="date", importance=1, sortable=True),
            DataFieldSpec(key="temperature_2m_max", label="Max Temperature", role="measure", type="number", unit="°C", importance=1),
            DataFieldSpec(key="temperature_2m_min", label="Min Temperature", role="measure", type="number", unit="°C", importance=2),
            DataFieldSpec(key="precipitation_sum", label="Precipitation", role="measure", type="number", unit="mm", importance=2),
        ],
        primary_measure_key="temperature_2m_max",
        time_key="date",
    ).model_dump()


def fetch_weather(source_config: dict) -> dict:
    latitude = source_config.get("latitude", 1.3521)
    longitude = source_config.get("longitude", 103.8198)

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "timezone": "auto"
    }

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()
    data = response.json()

    data_spec = build_weather_data_spec(data.get("daily", {}))

    return {
        "status": "success",
        "connector": "weather_connector",
        "card_type": "weather_forecast",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "latest_data": {
            "latitude": latitude,
            "longitude": longitude,
            "current": data.get("current", {}),
            "daily": data.get("daily", {})
        },
        "history_points": [
            {
                "label": date,
                "metric_name": "temperature_2m_max",
                "metric_value": temp,
                "raw_data": {
                    "date": date,
                    "temperature_2m_max": temp
                }
            }
            for date, temp in zip(
                data.get("daily", {}).get("time", []),
                data.get("daily", {}).get("temperature_2m_max", [])
            )
        ],
        "sources": [
            {
                "title": "Open-Meteo Forecast API",
                "url": "https://open-meteo.com/"
            }
        ],
        "errors": [],
        "data_spec": data_spec,
    }
