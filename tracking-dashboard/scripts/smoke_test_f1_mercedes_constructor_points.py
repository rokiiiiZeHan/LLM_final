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
        response = llm_parser.parse_user_task("Track Mercedes team points")
        assert response.status == "ready", response
        assert response.domain == "f1", response
        assert response.needs_clarification is False, response
        assert response.proposals, response
        proposal = response.proposals[0]
        assert proposal.connector == "f1_connector", proposal
        assert proposal.required_fields["metric_intent"] == "constructor_points", proposal
        assert proposal.required_fields["constructor"] == "Mercedes", proposal
    finally:
        llm_parser.is_deepseek_enabled = original_enabled
    print("F1 Mercedes constructor points smoke test passed.")


if __name__ == "__main__":
    main()
