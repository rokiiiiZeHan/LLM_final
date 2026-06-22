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
        response = llm_parser.parse_user_task("Track F1 points")
        assert response.status == "needs_clarification", response
        assert response.domain == "f1", response
        assert response.needs_clarification is True, response
        assert not response.proposals, response
        assert response.tracking_plan["source"]["connector"] == "f1_connector", response
        assert response.tracking_plan["extraction"]["target_metric"] == "driver_points", response
        pending_task_spec = response.pending_task_spec or {}
        extracted_slots = pending_task_spec.get("extracted_slots") or {}
        assert extracted_slots.get("driver_number") in (None, ""), response
        assert any("driver or constructor/team" in question.lower() for question in response.clarification_questions), response
    finally:
        llm_parser.is_deepseek_enabled = original_enabled
    print("F1 points without target clarification smoke test passed.")


if __name__ == "__main__":
    main()
