from __future__ import annotations

import ipaddress
import socket
import time
from typing import Any
from urllib.parse import urljoin, urlparse

import requests

MAX_REDIRECTS = 5
REQUEST_TIMEOUT_SECONDS = 5.0
URL_CHECK_CACHE_TTL_SECONDS = 120.0
_URL_CHECK_CACHE: dict[str, tuple[float, tuple[bool, str, dict[str, Any] | None]]] = {}

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def _is_blocked_ip(ip_str: str) -> bool:
    """Returns True if an IP address is loopback, private, link-local, multicast, or reserved."""
    try:
        ip_obj = ipaddress.ip_address(ip_str.split("%", 1)[0])
    except ValueError:
        return True

    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped:
        ip_obj = ip_obj.ipv4_mapped

    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def _validate_target_host(url: str) -> tuple[bool, str]:
    """Validates scheme, hostname, and all resolved IP addresses before making a request."""
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
        return False, "Only http:// and https:// web addresses are supported."

    hostname = (parsed.hostname or "").strip().rstrip(".").lower()
    if not hostname or hostname in ("localhost",) or hostname.endswith(".localhost"):
        return False, "That web address is not allowed."

    try:
        literal_ip = ipaddress.ip_address(hostname)
        if _is_blocked_ip(str(literal_ip)):
            return False, "That web address is not allowed."
        return True, url
    except ValueError:
        pass

    try:
        addr_info = socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return False, "I couldn't reach that address. Check it and send it again."

    resolved_ips = {item[4][0] for item in addr_info if item and item[4]}
    if not resolved_ips:
        return False, "I couldn't reach that address. Check it and send it again."

    for ip_str in resolved_ips:
        if _is_blocked_ip(ip_str):
            return False, "That web address is not allowed."

    return True, url


def _normalize_candidate_url(raw: str) -> tuple[bool, str]:
    url = (raw or "").strip()
    if not url or " " in url or "." not in url:
        return False, "That doesn't look like a web address."

    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url

    if not urlparse(url).netloc:
        return False, "That doesn't look like a web address."

    return True, url


def _check_url_internal(raw: str) -> tuple[bool, str, dict[str, Any] | None]:
    """Validates URL/SSRF/redirects and inspects the final response for WAF signals in one pass."""
    valid_fmt, normalized_or_msg = _normalize_candidate_url(raw)
    if not valid_fmt:
        return False, normalized_or_msg, None

    cache_key = normalized_or_msg.lower()
    now = time.monotonic()
    cached = _URL_CHECK_CACHE.get(cache_key)
    if cached and cached[0] > now:
        return cached[1]

    current_url = normalized_or_msg
    session = requests.Session()
    session.headers.update(REQUEST_HEADERS)

    try:
        for _ in range(MAX_REDIRECTS + 1):
            host_ok, host_msg = _validate_target_host(current_url)
            if not host_ok:
                result = (False, host_msg, None)
                _URL_CHECK_CACHE[cache_key] = (now + 30.0, result)
                return result

            resp = session.get(
                current_url,
                timeout=REQUEST_TIMEOUT_SECONDS,
                allow_redirects=False,
            )

            if resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("Location")
                if not location:
                    return False, "I couldn't reach that address. Check it and send it again.", None
                current_url = urljoin(current_url, location)
                continue

            if resp.status_code in (404, 410):
                result = (False, f"That page doesn't exist (error {resp.status_code}). Send a working link.", None)
                _URL_CHECK_CACHE[cache_key] = (now + 30.0, result)
                return result

            from scraper.waftag import detect_protection_from_response

            protection = detect_protection_from_response(resp)
            result = (True, current_url, protection)
            _URL_CHECK_CACHE[cache_key] = (now + URL_CHECK_CACHE_TTL_SECONDS, result)
            return result

        return False, "Too many redirects while checking that address.", None
    except requests.RequestException:
        return False, "I couldn't reach that address. Check it and send it again.", None
    finally:
        session.close()


def check_url(raw: str) -> tuple[bool, str]:
    """Returns (True, clean_url) or (False, message_for_user)."""
    ok, result, _ = _check_url_internal(raw)
    return ok, result


def check_url_with_protection(raw: str) -> tuple[bool, str, dict[str, Any] | None]:
    """Returns (True, clean_url, protection_dict) using a single fetch."""
    return _check_url_internal(raw)
