from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from url_safety import normalize_user_url, validate_public_http_url


def main() -> None:
    inputs = [
        "https://www.nba.com/games",
        "[www.nba.com/games](http://www.nba.com/games)",
        "nba.com/games",
    ]
    normalized = [normalize_user_url(value) for value in inputs]
    assert normalized[0] == "https://www.nba.com/games", normalized
    assert normalized[1] == "http://www.nba.com/games", normalized
    assert normalized[2] == "https://nba.com/games", normalized

    result = validate_public_http_url("https://www.nba.com/games")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result.get("reason") == "dns_resolution_failed":
        print("NBA safety validation skipped due to DNS resolution failure.")
        return
    assert result.get("reason") != "blocked_private_ip", result
    assert result.get("reason") != "blocked_localhost", result
    print("NBA URL safety smoke tests passed.")


if __name__ == "__main__":
    main()
