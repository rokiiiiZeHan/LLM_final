from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from page_monitor_field_discovery import discover_fields_from_html


FIXTURE = ROOT / "evaluation" / "fixtures" / "embedded_score.html"


def main() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    result = discover_fields_from_html(
        html=html,
        target_metric="score",
        candidate_labels=["score", "points", "homeScore", "awayScore"],
        url="fixture://embedded_score.html",
    )
    assert result["status"] == "success", result
    candidates = result["field_candidates"]
    assert candidates, result
    assert any(candidate["source"] == "embedded_json" for candidate in candidates), candidates
    assert any(candidate["label"] in {"homeScore", "awayScore"} for candidate in candidates), candidates
    print("Page monitor embedded JSON smoke tests passed.")


if __name__ == "__main__":
    main()
