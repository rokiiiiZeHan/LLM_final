from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from page_monitor_fetcher import fetch_public_html
from url_safety import validate_public_http_url


class FakeResponse:
    def __init__(self, *, status_code: int = 200, url: str = "", location: str | None = None, html: str = "<html></html>") -> None:
        self.status_code = status_code
        self.url = url
        self.headers = {"Content-Type": "text/html; charset=utf-8"}
        if location:
            self.headers["Location"] = location
        self.encoding = "utf-8"
        self._html = html

    def iter_content(self, chunk_size: int = 8192):
        data = self._html.encode("utf-8")
        for start in range(0, len(data), chunk_size):
            yield data[start : start + chunk_size]

    def close(self) -> None:
        return None


class FakeSession:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self._responses = list(responses)

    def get(self, *args, **kwargs):
        return self._responses.pop(0)


def main() -> None:
    blocked = [
        "file:///etc/passwd",
        "javascript:alert(1)",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://10.0.0.1",
        "http://192.168.1.1",
        "http://172.16.0.1",
        "http://[::1]/",
    ]
    for value in blocked:
        result = validate_public_http_url(value)
        assert not result["ok"], (value, result)

    allowed = validate_public_http_url("https://93.184.216.34")
    assert allowed["ok"], allowed
    assert allowed["allowed"], allowed

    def mock_public_dns(hostname, port, family=0, type=0):
        return [
            (2, 1, 6, "", ("23.1.2.3", 0)),
        ]

    def mock_private_dns(hostname, port, family=0, type=0):
        return [
            (2, 1, 6, "", ("10.0.0.1", 0)),
        ]

    def mock_loopback_dns(hostname, port, family=0, type=0):
        return [
            (2, 1, 6, "", ("127.0.0.1", 0)),
        ]

    assert validate_public_http_url("https://www.nba.com/games", resolver=mock_public_dns)["allowed"] is True
    private_dns_result = validate_public_http_url("https://www.nba.com/games", resolver=mock_private_dns)
    assert private_dns_result["allowed"] is False, private_dns_result
    assert private_dns_result["reason"] == "blocked_private_ip", private_dns_result
    loopback_dns_result = validate_public_http_url("https://www.nba.com/games", resolver=mock_loopback_dns)
    assert loopback_dns_result["allowed"] is False, loopback_dns_result
    assert loopback_dns_result["reason"] == "blocked_loopback_ip", loopback_dns_result

    redirect_result = fetch_public_html(
        "https://93.184.216.34/start",
        session=FakeSession(
            [
                FakeResponse(status_code=302, url="https://93.184.216.34/start", location="http://127.0.0.1:8000/private"),
            ]
        ),
    )
    assert redirect_result["status"] == "error", redirect_result
    assert redirect_result["error_reason"] == "blocked_redirect_target", redirect_result
    print("URL safety smoke tests passed.")


if __name__ == "__main__":
    main()
