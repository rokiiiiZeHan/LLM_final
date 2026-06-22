from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import app
import llm_parser


def main() -> None:
    original_enabled = llm_parser.is_deepseek_enabled
    client = TestClient(app)
    try:
        llm_parser.is_deepseek_enabled = lambda: False
        response = client.post("/api/parse-task", json={"user_query": "追踪 Leclerc 积分趋势"})
        body = response.json()
        assert body["status"] == "needs_clarification", body
        response = client.post(
            "/api/clarify-task",
            json={"pending_plan_id": body["pending_plan_id"], "answer": "可以，先创建当前积分排名卡片"},
        )
        body = response.json()
        assert body["status"] == "ready", body
        proposal = body["proposals"][0]
        assert proposal["required_fields"]["metric_intent"] == "driver_points", proposal
        assert proposal["visualization"]["expected_data_kind"] == "ranking", proposal
        assert proposal["visualization"]["expected_view_type"] == "composite", proposal
    finally:
        llm_parser.is_deepseek_enabled = original_enabled
    print("F1 trend downgrade clarification smoke test passed.")


if __name__ == "__main__":
    main()
