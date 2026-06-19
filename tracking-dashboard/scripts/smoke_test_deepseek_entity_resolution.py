from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from llm_client import is_deepseek_enabled


QUERIES = [
    "追踪石家庄天气",
    "追踪 Leclerc 最近的圈速",
    "追踪 Leclerc 本赛季积分",
    "追踪这个网页里的面包价格：https://example.com/bread",
    "追踪面包价格",
    "给我讲个笑话",
]


def main() -> None:
    if not is_deepseek_enabled():
        print("Skipped live DeepSeek entity-resolution test: DEEPSEEK_API_KEY is not configured.")
        return

    if importlib.util.find_spec("openai") is None:
        print("Skipped live DeepSeek entity-resolution test: openai SDK is not installed.")
        return

    import llm_parser

    weather = llm_parser.parse_user_task(QUERIES[0]).model_dump()
    assert weather["tracking_plan"]["source_strategy"] == "known_connector"
    assert weather["resolver_status"] in {"resolved", "skipped"}
    assert weather["unsupported_reason"] is None

    f1_lap = llm_parser.parse_user_task(QUERIES[1]).model_dump()
    assert f1_lap["tracking_plan"]["source_strategy"] == "known_connector"
    assert f1_lap["resolver_status"] in {"resolved", "skipped"}

    f1_points = llm_parser.parse_user_task(QUERIES[2]).model_dump()
    assert not f1_points["proposals"]
    assert f1_points["tracking_plan"]["source_strategy"] == "known_connector"

    page_monitor = llm_parser.parse_user_task(QUERIES[3]).model_dump()
    assert page_monitor["tracking_plan"]["source_strategy"] == "page_monitor"
    assert page_monitor["tracking_plan"]["source"]["url"]
    assert page_monitor["tracking_plan"]["extraction"]["candidate_labels"]

    page_monitor_missing_url = llm_parser.parse_user_task(QUERIES[4]).model_dump()
    assert page_monitor_missing_url["tracking_plan"]["source_strategy"] == "page_monitor"
    assert page_monitor_missing_url["needs_clarification"] is True
    assert page_monitor_missing_url["clarification_questions"]

    unsupported = llm_parser.parse_user_task(QUERIES[5]).model_dump()
    assert not unsupported["proposals"]
    assert unsupported["unsupported_reason"] or unsupported["tracking_plan"]["status"] == "unsupported"

    for query, payload in zip(
        QUERIES,
        [weather, f1_lap, f1_points, page_monitor, page_monitor_missing_url, unsupported],
        strict=True,
    ):
        print(
            {
                "query": query,
                "strategy": payload.get("tracking_plan", {}).get("source_strategy"),
                "status": payload.get("tracking_plan", {}).get("status"),
                "resolver_status": payload.get("resolver_status"),
                "planner_source": payload.get("planner_source"),
                "validation_status": payload.get("llm_validation_status"),
            }
        )

    print("Live DeepSeek entity-resolution smoke tests passed.")


if __name__ == "__main__":
    main()
