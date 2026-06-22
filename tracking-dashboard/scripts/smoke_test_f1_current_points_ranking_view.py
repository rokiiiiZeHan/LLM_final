from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import llm_parser


def main() -> None:
    original_enabled = llm_parser.is_deepseek_enabled
    try:
        llm_parser.is_deepseek_enabled = lambda: False
        response = llm_parser.parse_user_task("追踪 Leclerc 本赛季积分")
        assert response.status == "ready", response
        proposal = response.proposals[0]
        assert proposal.required_fields["metric_intent"] == "driver_points", proposal
        assert proposal.visualization.expected_data_kind == "ranking", proposal
        assert proposal.visualization.expected_view_type == "composite", proposal
        assert proposal.visualization.chart_type != "line", proposal
    finally:
        llm_parser.is_deepseek_enabled = original_enabled
    print("F1 current points ranking-view smoke test passed.")


if __name__ == "__main__":
    main()
