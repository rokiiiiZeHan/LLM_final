from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from task_planner import build_task_spec


TEST_QUERIES = [
    "\u5e2e\u6211\u8ffd\u8e2a\u65b0\u52a0\u5761\u5929\u6c14",
    "\u770b\u6700\u8fd1\u4e00\u5468 Python GitHub \u70ed\u95e8\u9879\u76ee",
    "\u8ffd\u8e2a Leclerc \u6700\u8fd1\u7684\u5708\u901f",
    "\u76d1\u63a7\u65b0\u52a0\u5761\u5230\u4e1c\u4eac\u7684\u673a\u7968\u4ef7\u683c\uff0c\u51fa\u53d1\u65e5\u671f 2026-07-15",
    "\u6211\u8981\u8ffd\u8e2a NBA",
    "Track F1 ticket prices",
    "\u8ffd\u8e2a\u9762\u5305\u4ef7\u683c",
]


def main() -> None:
    for query in TEST_QUERIES:
        task_spec = build_task_spec(query)
        print(f"\nQuery: {query}")
        print(task_spec.model_dump_json(indent=2))

    weather = build_task_spec("\u5e2e\u6211\u8ffd\u8e2a\u65b0\u52a0\u5761\u5929\u6c14")
    assert weather.domain == "weather"
    assert weather.object_type == "city_weather"
    assert weather.metric_intent == "temperature"
    assert weather.extracted_slots["location_name"] == "Singapore"
    assert weather.confidence > 0.7

    github = build_task_spec("\u770b\u6700\u8fd1\u4e00\u5468 Python GitHub \u70ed\u95e8\u9879\u76ee")
    assert github.domain == "github"
    assert github.operation == "top_n_ranking"
    assert github.extracted_slots["days"] == 7
    assert github.extracted_slots["language"] == "Python"
    assert github.confidence > 0.7

    f1 = build_task_spec("\u8ffd\u8e2a Leclerc \u6700\u8fd1\u7684\u5708\u901f")
    assert f1.domain == "f1"
    assert f1.metric_intent == "lap_duration"
    assert f1.extracted_slots["driver_number"] == 16
    assert f1.confidence > 0.7

    flight = build_task_spec("\u76d1\u63a7\u65b0\u52a0\u5761\u5230\u4e1c\u4eac\u7684\u673a\u7968\u4ef7\u683c\uff0c\u51fa\u53d1\u65e5\u671f 2026-07-15")
    assert flight.domain == "flight_price"
    assert flight.object_type == "flight_route"
    assert flight.extracted_slots["origin"] == "SIN"
    assert flight.extracted_slots["destination"] == "TYO"
    assert flight.extracted_slots["departure_date"] == "2026-07-15"

    nba = build_task_spec("\u6211\u8981\u8ffd\u8e2a NBA")
    assert nba.domain == "sports"

    f1_ticket = build_task_spec("Track F1 ticket prices")
    assert f1_ticket.domain == "event_ticket"

    bread = build_task_spec("\u8ffd\u8e2a\u9762\u5305\u4ef7\u683c")
    assert bread.domain == "shopping_price"

    print("\nAll task spec smoke tests passed.")


if __name__ == "__main__":
    main()
