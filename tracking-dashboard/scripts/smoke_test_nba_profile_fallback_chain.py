from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import page_monitor_site_profiles as profiles


def main() -> None:
    original_fetch = profiles.fetch_nba_scoreboard
    original_load_fixture = profiles.load_nba_scoreboard_fixture
    try:
        profiles.fetch_nba_scoreboard = lambda **kwargs: {
            "ok": False,
            "source_type": None,
            "records": [],
            "warning": "live_json_failed",
            "error_reason": "live_json_failed",
        }
        profiles.load_nba_scoreboard_fixture = lambda: {
            "source_type": "demo_fallback",
            "warning": "Demo fallback NBA scoreboard data used because live fetch failed.",
            "records": [
                {
                    "game_date": "2026-06-22T19:30:00Z",
                    "status": "Final",
                    "home_team": "76ers",
                    "away_team": "Knicks",
                    "home_score": 114,
                    "away_score": 144,
                }
            ],
        }
        candidates = profiles.extract_profile_candidates("nba_games", "https://www.nba.com/games", "", "scores", ["games", "score"])
        assert candidates, candidates
        top = candidates[0]
        assert top["label"] == "Daily game scores", top
        assert top["source_type"] == "demo_fallback", top
    finally:
        profiles.fetch_nba_scoreboard = original_fetch
        profiles.load_nba_scoreboard_fixture = original_load_fixture
    print("NBA profile fallback-chain smoke test passed.")


if __name__ == "__main__":
    main()
