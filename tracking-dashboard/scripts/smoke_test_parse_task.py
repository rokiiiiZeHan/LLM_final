from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from llm_parser import parse_task_with_retriever


def _assert_weather() -> None:
    response = parse_task_with_retriever("帮我追踪新加坡天气")
    print("\n[weather]")
    print(response.model_dump_json(indent=2))
    assert response.needs_clarification is False
    assert response.proposals[0].connector == "weather_connector"


def _assert_github() -> None:
    response = parse_task_with_retriever("看最近一周 Python GitHub 热门项目")
    print("\n[github]")
    print(response.model_dump_json(indent=2))
    proposal = response.proposals[0]
    assert response.needs_clarification is False
    assert proposal.connector == "github_trending_connector"
    assert proposal.required_fields["days"] == 7
    assert proposal.required_fields["language"] == "Python"


def _assert_f1() -> None:
    response = parse_task_with_retriever("追踪 Leclerc 最近的圈速")
    print("\n[f1]")
    print(response.model_dump_json(indent=2))
    proposal = response.proposals[0]
    assert response.needs_clarification is False
    assert proposal.connector == "f1_connector"
    assert proposal.required_fields["driver_number"] == 16


def _assert_flight() -> None:
    response = parse_task_with_retriever("监控新加坡到东京的机票价格，出发日期 2026-07-15")
    print("\n[flight]")
    print(response.model_dump_json(indent=2))
    proposal = response.proposals[0]
    assert response.needs_clarification is False
    assert proposal.connector == "flight_price_connector"
    assert proposal.required_fields["origin"] == "SIN"
    assert proposal.required_fields["destination"] == "TYO"
    assert proposal.required_fields["departure_date"] == "2026-07-15"


def _assert_weather_clarification() -> None:
    response = parse_task_with_retriever("帮我追踪天气")
    print("\n[weather clarification]")
    print(response.model_dump_json(indent=2))
    assert response.needs_clarification is True
    assert response.clarification_questions


def _assert_f1_clarification() -> None:
    response = parse_task_with_retriever("追踪 F1 圈速")
    print("\n[f1 clarification]")
    print(response.model_dump_json(indent=2))
    assert response.needs_clarification is True
    assert response.clarification_questions


def main() -> None:
    _assert_weather()
    _assert_github()
    _assert_f1()
    _assert_flight()
    _assert_weather_clarification()
    _assert_f1_clarification()
    print("\nAll parse-task smoke tests passed.")


if __name__ == "__main__":
    main()
