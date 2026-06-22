from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from nba_scoreboard_source import fetch_nba_scoreboard


class FakeResponse:
    status_code = 200

    def json(self):
        return {
            "scoreboard": {
                "games": [
                    {
                        "gameId": "1",
                        "gameStatusText": "Final",
                        "gameTimeUTC": "2026-06-22T19:30:00Z",
                        "homeTeam": {"teamName": "76ers", "score": "114", "leaders": [{"name": "Tyrese Maxey"}]},
                        "awayTeam": {"teamName": "Knicks", "score": "144", "leaders": [{"name": "Jalen Brunson"}]},
                    }
                ]
            }
        }


class FakeSession:
    def get(self, *args, **kwargs):
        return FakeResponse()


def main() -> None:
    payload = fetch_nba_scoreboard(session=FakeSession(), allow_fixture_fallback=False)
    assert payload["ok"] is True, payload
    assert payload["source_type"] == "live_json", payload
    assert payload["records"][0]["away_team"] == "Knicks", payload
    print("NBA scoreboard source smoke test passed.")


if __name__ == "__main__":
    main()
