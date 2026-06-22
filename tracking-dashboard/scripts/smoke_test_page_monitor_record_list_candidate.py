from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from page_monitor_field_discovery import discover_fields_from_html


def main() -> None:
    html = (ROOT / "evaluation" / "fixtures" / "nba_games_profile.html").read_text(encoding="utf-8")
    result = discover_fields_from_html(
        html=html,
        target_metric="points",
        candidate_labels=["games", "score", "homeTeam.score", "awayTeam.score"],
        url="https://www.nba.com/games",
    )
    candidates = result["field_candidates"]
    assert candidates, result
    top = candidates[0]
    assert top["label"] == "Daily game scores", top
    assert top["metric_type"] == "record_list", top
    assert top["records"], top
    print("Page monitor record_list candidate smoke tests passed.")


if __name__ == "__main__":
    main()
