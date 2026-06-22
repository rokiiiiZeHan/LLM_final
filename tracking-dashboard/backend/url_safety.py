from __future__ import annotations

import ipaddress
import re
import socket
from typing import Any, Callable
from urllib.parse import urlparse


ALLOWED_HTTP_SCHEMES = {"http", "https"}
BLOCKED_SCHEMES = {"file", "ftp", "data", "javascript", "chrome", "about"}
LOCAL_HOSTS = {"localhost", "0.0.0.0", "::1"}
TRAILING_URL_PUNCTUATION = ",.;:!?)]}>\"'\u3002\uff0c\uff1b\uff1a\uff01\uff1f\u3001\u201d\u2019"
LEADING_URL_WRAPPERS = "\"'(<[\u201c\u2018"
DOMAIN_LIKE_RE = re.compile(
    r"^(?:www\.)?(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}(?::\d+)?(?:[/?#].*)?$",
    re.IGNORECASE,
)
MARKDOWN_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
SHARED_ADDRESS_SPACE = ipaddress.ip_network("100.64.0.0/10")
BENCHMARK_TEST_NETWORK = ipaddress.ip_network("198.18.0.0/15")


def normalize_user_url(raw_url: str) -> str:
    text = (raw_url or "").strip()
    if not text:
        return ""

    markdown_match = MARKDOWN_LINK_RE.search(text)
    if markdown_match:
        text = markdown_match.group(1).strip()

    while text and text[0] in LEADING_URL_WRAPPERS:
        text = text[1:].lstrip()

    text = _strip_trailing_url_punctuation(text)
    if not text:
        return ""

    parsed = urlparse(text)
    if not parsed.scheme:
        candidate = text.strip()
        if candidate.startswith("//"):
            text = f"https:{candidate}"
        elif DOMAIN_LIKE_RE.match(candidate):
            text = f"https://{candidate}"

    return _strip_trailing_url_punctuation(text.strip())


def classify_ip(ip: str) -> dict[str, Any]:
    ip_obj = ipaddress.ip_address(ip)
    return {
        "ip": str(ip_obj),
        "version": ip_obj.version,
        "is_private": ip_obj.is_private,
        "is_benchmark_test": ip_obj.version == 4 and ip_obj in BENCHMARK_TEST_NETWORK,
        "is_loopback": ip_obj.is_loopback,
        "is_link_local": ip_obj.is_link_local,
        "is_multicast": ip_obj.is_multicast,
        "is_unspecified": ip_obj.is_unspecified,
        "is_reserved": ip_obj.is_reserved,
        "is_global": ip_obj.is_global,
        "is_shared": ip_obj.version == 4 and ip_obj in SHARED_ADDRESS_SPACE,
    }


def is_blocked_ip(ip_info: dict[str, Any]) -> tuple[bool, str | None]:
    if ip_info["is_loopback"]:
        return True, "blocked_loopback_ip"
    if ip_info["is_benchmark_test"]:
        return False, None
    if ip_info["is_private"]:
        return True, "blocked_private_ip"
    if ip_info["is_link_local"]:
        return True, "blocked_link_local_ip"
    if ip_info["is_multicast"]:
        return True, "blocked_multicast_ip"
    if ip_info["is_unspecified"]:
        return True, "blocked_unspecified_ip"
    if ip_info["is_shared"]:
        return True, "blocked_shared_ip"
    return False, None


def resolve_host_public_ips(
    hostname: str,
    *,
    resolver: Callable[..., Any] = socket.getaddrinfo,
) -> dict[str, Any]:
    normalized_host = (hostname or "").strip().lower()
    if not normalized_host:
        return _error("invalid_url", "A hostname is required for public URL validation.")

    try:
        infos = resolver(normalized_host, None, family=socket.AF_UNSPEC, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return _error("dns_resolution_failed", "The domain could not be resolved. Please check the URL.")
    except Exception as exc:
        return _error("dns_resolution_failed", f"Host resolution failed: {exc.__class__.__name__}.")

    classifications: list[dict[str, Any]] = []
    seen: set[str] = set()
    for info in infos:
        address = info[4][0]
        if address in seen:
            continue
        seen.add(address)
        try:
            classifications.append(classify_ip(address))
        except ValueError:
            continue

    if not classifications:
        return _error("dns_resolution_failed", "The domain could not be resolved. Please check the URL.")

    blocked_entries: list[dict[str, Any]] = []
    block_reason: str | None = None
    for ip_info in classifications:
        blocked, reason = is_blocked_ip(ip_info)
        if blocked:
            blocked_entries.append(ip_info)
            block_reason = block_reason or reason

    if blocked_entries:
        return {
            "ok": False,
            "allowed": False,
            "reason": block_reason or "blocked_private_ip",
            "message": _reason_message(block_reason or "blocked_private_ip"),
            "hostname": normalized_host,
            "resolved_ips": classifications,
            "blocked_ips": blocked_entries,
        }

    return {
        "ok": True,
        "allowed": True,
        "reason": None,
        "message": None,
        "hostname": normalized_host,
        "resolved_ips": classifications,
    }


def validate_public_http_url(url: str, *, resolver: Callable[..., Any] = socket.getaddrinfo) -> dict[str, Any]:
    normalized_url = normalize_user_url(url)
    if not normalized_url:
        return _error("invalid_url", "A public URL is required.")

    parsed = urlparse(normalized_url)
    scheme = (parsed.scheme or "").lower()
    hostname = (parsed.hostname or "").strip().lower()

    if not scheme:
        return _error("invalid_url", "A valid http or https URL is required.", normalized_url=normalized_url)
    if scheme in BLOCKED_SCHEMES or scheme not in ALLOWED_HTTP_SCHEMES:
        return _error("blocked_scheme", "Only public http and https URLs are allowed.", normalized_url=normalized_url)
    if not hostname:
        return _error("invalid_url", "A valid URL hostname is required.", normalized_url=normalized_url)
    if hostname in LOCAL_HOSTS or hostname.endswith(".localhost") or hostname.endswith(".local") or hostname.endswith(".internal"):
        return _error(
            "blocked_localhost",
            "Localhost, .local, and internal hosts are not allowed.",
            normalized_url=normalized_url,
            hostname=hostname,
        )

    try:
        ip_info = classify_ip(hostname)
    except ValueError:
        resolution = resolve_host_public_ips(hostname, resolver=resolver)
        resolution["normalized_url"] = normalized_url
        return resolution

    blocked, reason = is_blocked_ip(ip_info)
    if blocked:
        return _error(
            reason or "blocked_private_ip",
            _reason_message(reason or "blocked_private_ip"),
            normalized_url=normalized_url,
            hostname=hostname,
            resolved_ips=[ip_info],
            blocked_ips=[ip_info],
        )

    return {
        "ok": True,
        "allowed": True,
        "reason": None,
        "message": None,
        "normalized_url": normalized_url,
        "hostname": hostname,
        "resolved_ips": [ip_info],
    }


def _strip_trailing_url_punctuation(text: str) -> str:
    value = text.strip()
    while value and value[-1] in TRAILING_URL_PUNCTUATION:
        value = value[:-1].rstrip()
    return value


def _reason_message(reason: str) -> str:
    messages = {
        "blocked_private_ip": "This URL resolves to a private network address, so it was blocked for safety.",
        "blocked_loopback_ip": "This URL resolves to a loopback address, so it was blocked for safety.",
        "blocked_link_local_ip": "This URL resolves to a link-local address, so it was blocked for safety.",
        "blocked_multicast_ip": "This URL resolves to a multicast address, so it was blocked for safety.",
        "blocked_unspecified_ip": "This URL resolves to an unspecified address, so it was blocked for safety.",
        "blocked_shared_ip": "This URL resolves to a shared carrier-grade NAT address, so it was blocked for safety.",
    }
    return messages.get(reason, "This URL was blocked by the public URL safety policy.")


def _error(reason: str, message: str, **extra: Any) -> dict[str, Any]:
    return {
        "ok": False,
        "allowed": False,
        "reason": reason,
        "message": message,
        **extra,
    }
