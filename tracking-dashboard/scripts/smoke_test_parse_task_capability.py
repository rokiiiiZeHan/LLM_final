from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from llm_parser import parse_task_with_retriever


def _print_response(query: str):
    response = parse_task_with_retriever(query)
    print(f"\nQuery: {query}")
    print(response.model_dump_json(indent=2))
    return response


def main() -> None:
    weather = _print_response("\u5e2e\u6211\u8ffd\u8e2a\u65b0\u52a0\u5761\u5929\u6c14")
    assert weather.needs_clarification is False
    assert weather.proposals[0].connector == "weather_connector"
    assert weather.proposals[0].visualization.expected_data_kind == "time_series"
    assert weather.proposals[0].visualization.expected_view_type == "line_chart"

    github = _print_response("\u770b\u6700\u8fd1\u4e00\u5468 Python GitHub \u70ed\u95e8\u9879\u76ee")
    assert github.needs_clarification is False
    assert github.proposals[0].connector == "github_trending_connector"
    assert github.proposals[0].visualization.expected_data_kind == "ranking"
    assert github.proposals[0].visualization.expected_view_type == "composite"

    f1 = _print_response("\u8ffd\u8e2a Leclerc \u6700\u8fd1\u7684\u5708\u901f")
    assert f1.needs_clarification is False
    assert f1.proposals[0].connector == "f1_connector"
    assert f1.proposals[0].visualization.expected_data_kind == "time_series"

    flight = _print_response("\u76d1\u63a7\u65b0\u52a0\u5761\u5230\u4e1c\u4eac\u7684\u673a\u7968\u4ef7\u683c\uff0c\u51fa\u53d1\u65e5\u671f 2026-07-15")
    assert flight.needs_clarification is False
    assert flight.proposals[0].connector == "flight_price_connector"
    assert flight.proposals[0].visualization.expected_data_kind == "price_history"

    nba = _print_response("\u6211\u8981\u8ffd\u8e2a NBA")
    assert nba.needs_clarification is True
    assert not nba.proposals
    assert "flight_price_connector" not in [proposal.connector for proposal in nba.proposals]

    f1_ticket = _print_response("Track F1 ticket prices")
    assert f1_ticket.needs_clarification is True
    assert not f1_ticket.proposals

    bread = _print_response("\u8ffd\u8e2a\u9762\u5305\u4ef7\u683c")
    assert bread.needs_clarification is True
    assert not bread.proposals

    weather_missing = _print_response("\u5e2e\u6211\u8ffd\u8e2a\u5929\u6c14")
    assert weather_missing.needs_clarification is True
    assert not weather_missing.proposals

    f1_result = _print_response("\u8ffd\u8e2a Leclerc \u7684\u6210\u7ee9")
    assert f1_result.needs_clarification is True
    assert not f1_result.proposals

    print("\nAll parse-task capability smoke tests passed.")


if __name__ == "__main__":
    main()
