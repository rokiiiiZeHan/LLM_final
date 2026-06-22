from __future__ import annotations

import sys
from pathlib import Path

import requests


ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from page_monitor_fetcher import fetch_public_html, validate_public_url


class FakeResponse:
    def __init__(
        self,
        *,
        url: str,
        html: str,
        content_type: str = "text/html; charset=utf-8",
        history=None,
        status_code: int = 200,
        location: str | None = None,
    ) -> None:
        self.url = url
        self.html = html
        self.headers = {"Content-Type": content_type}
        if location:
            self.headers["Location"] = location
        self.history = history or []
        self.encoding = "utf-8"
        self.status_code = status_code

    def raise_for_status(self) -> None:
        return None

    def iter_content(self, chunk_size: int = 8192):
        data = self.html.encode("utf-8")
        for start in range(0, len(data), chunk_size):
            yield data[start : start + chunk_size]

    def close(self) -> None:
        return None


class FakeSession:
    def __init__(self, response=None, error=None) -> None:
        self.response = response
        self.error = error

    def get(self, *args, **kwargs):
        if self.error:
            raise self.error
        return self.response


def main() -> None:
    assert validate_public_url("file:///tmp/test.html")
    assert validate_public_url("javascript://alert(1)")
    assert validate_public_url("http://localhost:8000/test")
    assert validate_public_url("http://127.0.0.1:8000/test")
    assert validate_public_url("http://192.168.0.10/test")

    html = "<html><body><div>Price: CNY 19.90</div></body></html>"
    result = fetch_public_html(
        "https://93.184.216.34/bread",
        session=FakeSession(response=FakeResponse(url="https://93.184.216.34/bread", html=html)),
    )
    assert result["status"] == "success", result
    assert "Price: CNY 19.90" in result["text"], result

    too_large = fetch_public_html(
        "https://93.184.216.34/big",
        session=FakeSession(response=FakeResponse(url="https://93.184.216.34/big", html="x" * 100)),
        max_bytes=32,
    )
    assert too_large["status"] == "error", too_large

    timeout = fetch_public_html(
        "https://93.184.216.34/slow",
        session=FakeSession(error=requests.Timeout("timeout")),
    )
    assert timeout["status"] == "error", timeout
    assert "timed out" in timeout["error"].lower(), timeout

    redirect_error = fetch_public_html(
        "https://93.184.216.34/redirect",
        session=FakeSession(
            response=FakeResponse(
                url="https://93.184.216.34/redirect",
                html=html,
                status_code=302,
                location="http://127.0.0.1:8000/private",
            )
        ),
        max_redirects=3,
    )
    assert redirect_error["status"] == "error", redirect_error
    assert redirect_error["error_reason"] == "blocked_redirect_target", redirect_error

    print("Page monitor fetcher smoke tests passed.")


if __name__ == "__main__":
    main()
