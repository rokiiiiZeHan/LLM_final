from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from url_safety import normalize_user_url


def main() -> None:
    assert normalize_user_url("nba.com") == "https://nba.com"
    assert normalize_user_url("[www.nba.com](http://www.nba.com)") == "http://www.nba.com"
    assert normalize_user_url(" https://www.nba.com/ ") == "https://www.nba.com/"
    assert normalize_user_url("https://example.com/bread\u3002") == "https://example.com/bread"
    assert normalize_user_url('"https://example.com/bread"') == "https://example.com/bread"
    print("Public URL normalization smoke tests passed.")


if __name__ == "__main__":
    main()
