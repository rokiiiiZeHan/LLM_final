from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from url_safety import validate_public_http_url


def main() -> None:
    result = validate_public_http_url("https://www.nba.com/games")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    assert "allowed" in result, result
    assert "normalized_url" in result or result.get("ok") is False, result
    if result.get("resolved_ips"):
        first = result["resolved_ips"][0]
        assert "ip" in first and "is_reserved" in first and "is_global" in first, result
    print("URL safety debug smoke tests passed.")


if __name__ == "__main__":
    main()
