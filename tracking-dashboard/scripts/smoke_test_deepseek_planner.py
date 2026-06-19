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
    "看最近一周 Python GitHub 热门项目",
    "追踪 Leclerc 最近的圈速",
    "追踪 Leclerc 本赛季积分",
    "追踪这个网页里的面包价格：https://example.com/bread",
    "追踪面包价格",
    "给我讲个笑话",
]


def main() -> None:
    if not is_deepseek_enabled():
        print("Skipped live DeepSeek test: DEEPSEEK_API_KEY is not configured.")
        return

    if importlib.util.find_spec("openai") is None:
        print("Skipped live DeepSeek test: openai SDK is not installed.")
        return

    import llm_parser

    for query in QUERIES:
        response = llm_parser.parse_user_task(query).model_dump()
        print(f"\nQuery: {query}")
        print(
            {
                "task_domain": response["domain"],
                "tracking_plan_status": response.get("tracking_plan", {}).get("status") if response.get("tracking_plan") else None,
                "source_strategy": response.get("tracking_plan", {}).get("source_strategy") if response.get("tracking_plan") else None,
                "planner_source": response.get("planner_source"),
                "validation_status": response.get("llm_validation_status"),
            }
        )


if __name__ == "__main__":
    main()
