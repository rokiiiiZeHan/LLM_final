from __future__ import annotations

from datetime import datetime, timezone

from data_spec import DataSpec, DataFieldSpec


def build_flight_price_data_spec(price_history: list[dict], currency: str) -> dict:
    records = [
        {
            "date": item["date"],
            "price": item["price"],
            "currency": currency,
        }
        for item in price_history
    ]
    return DataSpec(
        data_kind="price_history",
        title="Flight Price History",
        description="Mock price history for the selected flight route.",
        records=records,
        fields=[
            DataFieldSpec(key="date", label="Date", role="time", type="date", importance=1, sortable=True),
            DataFieldSpec(key="price", label="Price", role="measure", type="number", unit=currency, importance=1, sortable=True),
            DataFieldSpec(key="currency", label="Currency", role="category", type="string", importance=2),
        ],
        primary_measure_key="price",
        time_key="date",
    ).model_dump()


def fetch_flight_price(source_config: dict) -> dict:
    origin = source_config.get("origin", "SIN")
    destination = source_config.get("destination", "TYO")
    departure_date = source_config.get("departure_date", "2026-07-15")
    budget_line = source_config.get("budget_line", 2500)

    price_history = [
        {"date": "2026-05-01", "price": 2580},
        {"date": "2026-05-02", "price": 2520},
        {"date": "2026-05-03", "price": 2490},
        {"date": "2026-05-04", "price": 2420},
        {"date": "2026-05-05", "price": 2380},
    ]

    currency = "CNY"

    return {
        "status": "success",
        "connector": "flight_price_connector",
        "card_type": "flight_price_tracker",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "latest_data": {
            "origin": origin,
            "destination": destination,
            "departure_date": departure_date,
            "current_lowest_price": 2380,
            "price_history": price_history,
            "price_trend": "downward",
            "buying_advice": "watch",
            "budget_line": budget_line,
            "currency": currency,
        },
        "history_points": [
            {
                "label": item["date"],
                "metric_name": "price",
                "metric_value": item["price"],
                "raw_data": item,
            }
            for item in price_history
        ],
        "sources": [
            {
                "title": "Mock flight price fallback",
                "url": "",
            }
        ],
        "errors": [],
        "data_spec": build_flight_price_data_spec(price_history, currency),
    }
