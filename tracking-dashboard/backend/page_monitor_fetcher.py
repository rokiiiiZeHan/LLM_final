from __future__ import annotations

from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin

import requests

from url_safety import normalize_user_url, validate_public_http_url


DEFAULT_TIMEOUT = 8
DEFAULT_MAX_BYTES = 1_000_000
DEFAULT_MAX_REDIRECTS = 3
FETCH_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LLMTrackingDashboard/1.0; +https://example.local)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
REDIRECT_CODES = {301, 302, 303, 307, 308}


class _VisibleTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip_depth += 1
        elif tag in {"div", "p", "br", "li", "tr", "td", "th", "section", "article", "h1", "h2", "h3", "h4"}:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag in {"div", "p", "br", "li", "tr", "td", "th", "section", "article", "h1", "h2", "h3", "h4"}:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        text = " ".join(data.split())
        if text:
            self._parts.append(text)

    def get_text(self) -> str:
        lines = [" ".join(line.split()) for line in "".join(self._parts).splitlines()]
        return "\n".join(line for line in lines if line)


def extract_visible_text(html: str) -> str:
    parser = _VisibleTextParser()
    parser.feed(html)
    return parser.get_text()


def fetch_public_html(
    url: str,
    *,
    session: requests.Session | Any | None = None,
    timeout: int = DEFAULT_TIMEOUT,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_redirects: int = DEFAULT_MAX_REDIRECTS,
) -> dict[str, Any]:
    normalized_url = normalize_user_url(url)
    validation = validate_public_http_url(normalized_url)
    if not validation.get("ok"):
        return _error_result(
            normalized_url or url,
            validation.get("reason") or "invalid_url",
            validation.get("message") or "A public URL is required.",
            resolved_ips=validation.get("resolved_ips", []),
            debug=validation,
        )

    client = session or requests.Session()
    current_url = validation["normalized_url"]
    redirect_chain: list[str] = []
    response = None

    try:
        for redirect_index in range(max_redirects + 1):
            response = client.get(
                current_url,
                headers=FETCH_HEADERS,
                timeout=timeout,
                allow_redirects=False,
                stream=True,
                cookies={},
            )
            status_code = int(getattr(response, "status_code", 200))

            if status_code == 403:
                return _error_result(
                    normalized_url,
                    "remote_blocked",
                    "The remote site blocked this request or requires browser access.",
                    status_code=status_code,
                    final_url=current_url,
                    redirect_chain=redirect_chain,
                )
            if status_code == 429:
                return _error_result(
                    normalized_url,
                    "remote_rate_limited",
                    "The remote site rate-limited this request. Try again later.",
                    status_code=status_code,
                    final_url=current_url,
                    redirect_chain=redirect_chain,
                )

            if status_code in REDIRECT_CODES:
                location = response.headers.get("Location")
                if not location:
                    return _error_result(
                        normalized_url,
                        "redirect_missing_location",
                        "The remote site returned a redirect without a target URL.",
                        status_code=status_code,
                        final_url=current_url,
                        redirect_chain=redirect_chain,
                    )
                if redirect_index >= max_redirects:
                    return _error_result(
                        normalized_url,
                        "too_many_redirects",
                        "Too many redirects were encountered while fetching the page.",
                        status_code=status_code,
                        final_url=current_url,
                        redirect_chain=redirect_chain,
                    )

                next_url = normalize_user_url(urljoin(current_url, location))
                redirect_validation = validate_public_http_url(next_url)
                if not redirect_validation.get("ok"):
                    return _error_result(
                        normalized_url,
                        "blocked_redirect_target",
                        redirect_validation.get("message")
                        or "The remote site redirected to a blocked or non-public target.",
                        status_code=status_code,
                        final_url=next_url,
                        redirect_chain=redirect_chain + [next_url],
                        resolved_ips=redirect_validation.get("resolved_ips", []),
                        debug=redirect_validation,
                    )

                redirect_chain.append(next_url)
                current_url = redirect_validation["normalized_url"]
                response.close()
                response = None
                continue

            if status_code >= 400:
                return _error_result(
                    normalized_url,
                    "request_failed",
                    f"The remote site returned HTTP {status_code}.",
                    status_code=status_code,
                    final_url=current_url,
                    redirect_chain=redirect_chain,
                )

            content_type = (response.headers.get("Content-Type") or "").lower()
            if "html" not in content_type and not content_type.startswith("text/"):
                return _error_result(
                    normalized_url,
                    "unsupported_content_type",
                    "The target URL did not return HTML or plain text content.",
                    status_code=status_code,
                    final_url=current_url,
                    redirect_chain=redirect_chain,
                )

            chunks: list[bytes] = []
            total_bytes = 0
            for chunk in response.iter_content(chunk_size=8192):
                if not chunk:
                    continue
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    return _error_result(
                        normalized_url,
                        "response_too_large",
                        "The remote page exceeded the safe response size limit.",
                        status_code=status_code,
                        final_url=current_url,
                        redirect_chain=redirect_chain,
                    )
                chunks.append(chunk)

            encoding = getattr(response, "encoding", None) or "utf-8"
            html = b"".join(chunks).decode(encoding, errors="replace")
            text = extract_visible_text(html)
            return {
                "status": "success",
                "url": normalized_url,
                "final_url": current_url,
                "html": html,
                "text": text,
                "error": None,
                "error_reason": None,
                "status_code": status_code,
                "redirect_chain": redirect_chain,
            }

        return _error_result(
            normalized_url,
            "too_many_redirects",
            "Too many redirects were encountered while fetching the page.",
            final_url=current_url,
            redirect_chain=redirect_chain,
        )
    except requests.Timeout:
        return _error_result(
            normalized_url,
            "request_timeout",
            "The request timed out before the page could be fetched.",
            final_url=current_url,
            redirect_chain=redirect_chain,
        )
    except requests.RequestException as exc:
        return _error_result(
            normalized_url,
            "request_failed",
            f"Request failed: {exc.__class__.__name__}.",
            final_url=current_url,
            redirect_chain=redirect_chain,
        )
    except Exception as exc:
        return _error_result(
            normalized_url,
            "unexpected_fetch_failure",
            f"Unexpected fetch failure: {exc.__class__.__name__}.",
            final_url=current_url,
            redirect_chain=redirect_chain,
        )
    finally:
        if response is not None:
            try:
                response.close()
            except Exception:
                pass


def validate_public_url(url: str) -> str | None:
    validation = validate_public_http_url(url)
    return None if validation.get("ok") else validation.get("message")


def _error_result(
    url: str,
    reason: str,
    message: str,
    *,
    status_code: int | None = None,
    final_url: str | None = None,
    redirect_chain: list[str] | None = None,
    resolved_ips: list[dict[str, Any]] | None = None,
    debug: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "status": "error",
        "url": url,
        "final_url": final_url,
        "error": message,
        "error_reason": reason,
        "status_code": status_code,
        "redirect_chain": redirect_chain or [],
        "resolved_ips": resolved_ips or [],
        "debug": debug or {},
    }
