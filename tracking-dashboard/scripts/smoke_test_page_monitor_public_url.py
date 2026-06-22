from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from page_monitor_fetcher import fetch_public_html
from page_monitor_field_discovery import discover_fields_from_html


def main() -> None:
    result = fetch_public_html("https://www.nba.com/games")
    print(json.dumps({k: v for k, v in result.items() if k not in {"html", "text"}}, ensure_ascii=False, indent=2))
    assert result.get("error_reason") != "blocked_private_ip", result
    assert result.get("error_reason") != "blocked_localhost", result
    if result["status"] == "error":
        assert result["error_reason"] in {
            "remote_blocked",
            "remote_rate_limited",
            "request_timeout",
            "request_failed",
            "unsupported_content_type",
            "too_many_redirects",
        }, result
        print("Public URL fetch smoke test completed with non-safety failure reason.")
        return
    assert result["status"] == "success", result
    discovery = discover_fields_from_html(
        result["html"],
        target_metric="games",
        candidate_labels=["games", "schedule", "team", "score", "matchup"],
        url="https://www.nba.com/games",
    )
    assert discovery["field_candidates"], discovery
    print("Public URL fetch smoke tests passed.")


if __name__ == "__main__":
    main()
