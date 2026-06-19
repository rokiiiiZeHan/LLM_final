from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from embedding_connector_retriever import retrieve_connectors


TEST_CASES = [
    ("帮我追踪新加坡天气", "weather_connector"),
    ("看最近一周 Python GitHub 热门项目", "github_trending_connector"),
    ("追踪 Leclerc 最近的圈速", "f1_connector"),
    ("监控新加坡到东京的机票价格", "flight_price_connector"),
]


def main() -> None:
    failures = []
    for query, expected_top1 in TEST_CASES:
        results = retrieve_connectors(query, top_k=3)
        print(f"\nQuery: {query}")
        print(json.dumps(results, ensure_ascii=False, indent=2))
        if not results or results[0]["name"] != expected_top1:
            failures.append(
                {
                    "query": query,
                    "expected_top1": expected_top1,
                    "actual_top1": results[0]["name"] if results else None,
                }
            )

    if failures:
        raise AssertionError(json.dumps(failures, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
