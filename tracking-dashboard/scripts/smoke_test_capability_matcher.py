from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from capability_matcher import match_capability
from task_planner import build_task_spec


def _print_result(query: str) -> dict:
    task_spec = build_task_spec(query)
    result = match_capability(task_spec)
    print(f"\nQuery: {query}")
    print(task_spec.model_dump_json(indent=2))
    print(result)
    return result


def main() -> None:
    weather = _print_result("\u5e2e\u6211\u8ffd\u8e2a\u65b0\u52a0\u5761\u5929\u6c14")
    assert weather["status"] == "matched"
    assert weather["connector"] == "weather_connector"

    github = _print_result("\u770b\u6700\u8fd1\u4e00\u5468 Python GitHub \u70ed\u95e8\u9879\u76ee")
    assert github["status"] == "matched"
    assert github["connector"] == "github_trending_connector"

    f1 = _print_result("\u8ffd\u8e2a Leclerc \u6700\u8fd1\u7684\u5708\u901f")
    assert f1["status"] == "matched"
    assert f1["connector"] == "f1_connector"

    flight = _print_result("\u76d1\u63a7\u65b0\u52a0\u5761\u5230\u4e1c\u4eac\u7684\u673a\u7968\u4ef7\u683c\uff0c\u51fa\u53d1\u65e5\u671f 2026-07-15")
    assert flight["status"] == "matched"
    assert flight["connector"] == "flight_price_connector"

    nba = _print_result("\u6211\u8981\u8ffd\u8e2a NBA")
    assert nba["status"] == "unsupported"
    assert nba["connector"] is None

    f1_ticket = _print_result("Track F1 ticket prices")
    assert f1_ticket["status"] == "unsupported"
    assert f1_ticket["connector"] is None

    bread = _print_result("\u8ffd\u8e2a\u9762\u5305\u4ef7\u683c")
    assert bread["status"] == "unsupported"
    assert bread["connector"] is None

    weather_missing = _print_result("\u5e2e\u6211\u8ffd\u8e2a\u5929\u6c14")
    assert weather_missing["status"] == "needs_clarification"
    assert "location_name" in weather_missing["missing_slots"]

    f1_result = _print_result("\u8ffd\u8e2a Leclerc \u7684\u6210\u7ee9")
    assert f1_result["status"] == "unsupported"
    assert f1_result["connector"] is None

    print("\nAll capability matcher smoke tests passed.")


if __name__ == "__main__":
    main()
