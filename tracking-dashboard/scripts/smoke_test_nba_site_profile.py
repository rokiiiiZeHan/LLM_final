from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from page_monitor_site_profiles import detect_site_profile, extract_profile_candidates


def main() -> None:
    html = (ROOT / "evaluation" / "fixtures" / "nba_games_profile.html").read_text(encoding="utf-8")
    url = "https://www.nba.com/games"
    profile = detect_site_profile(url, html)
    assert profile == "nba_games", profile

    candidates = extract_profile_candidates(profile, url, html, "points", ["games", "score"])
    assert candidates, candidates
    top = candidates[0]
    assert top["label"] == "Daily game scores", top
    assert top["metric_type"] == "record_list", top
    assert top["confidence"] > 0.9, top
    top_labels = [candidate["label"] for candidate in candidates[:5]]
    assert "hideScoreStrip" not in top_labels, top_labels
    assert "enabled" not in top_labels, top_labels
    print("NBA site profile smoke tests passed.")


if __name__ == "__main__":
    main()
