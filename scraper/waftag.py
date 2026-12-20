from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup
import requests

PROTECTION_WARNING_MESSAGE = (
    "This site blocks bots and our dev is broke (₹0 proxy budget) — we'll try, may fail sometimes."
)

PROVIDER_MARKERS: dict[str, tuple[str, ...]] = {
    "Cloudflare": (
        "cf-ray",
        "__cf_bm",
        "cf_clearance",
        "attention required! | cloudflare",
        "just a moment...",
    ),
    "AWS WAF": (
        "x-amzn-waf-action",
        "aws-waf-token",
        "x-amz-cf-id",
    ),
    "Akamai": (
        "akamai-grn",
        "x-akamai-transformed",
    ),
    "Imperva / Incapsula": (
        "x-iinfo",
        "incap_ses_",
        "visid_incap_",
    ),
    "DataDome": (
        "x-datadome",
        "datadome",
    ),
}

CHALLENGE_PHRASES: tuple[str, ...] = (
    "verify you are human",
    "checking your browser",
    "access denied",
    "bot check",
    "captcha",
    "ddos-guard",
    "enable javascript and cookies",
)

_FAST_CHALLENGE_RE = re.compile(
    r"(verify you are human|checking your browser|access denied|bot check|captcha|"
    r"ddos-guard|enable javascript and cookies|cf-browser-verification|"
    r"attention required! \| cloudflare|just a moment\.\.\.|datadome|incapsula)",
    re.IGNORECASE,
)


def detect_protection_from_response(resp: requests.Response) -> dict[str, Any]:
    """Passively inspects an already-fetched HTTP response for WAF/bot signals."""
    content_type = (resp.headers.get("Content-Type") or "").lower()
    if content_type and "html" not in content_type and "text" not in content_type:
        is_blocked_status = resp.status_code in (403, 429, 503)
        return {
            "protected": is_blocked_status,
            "provider": "WAF / Challenge" if is_blocked_status else None,
            "status_code": resp.status_code,
            "reason": "non_html_blocked_status" if is_blocked_status else "non_html_content",
            "message": PROTECTION_WARNING_MESSAGE if is_blocked_status else None,
        }

    header_parts = [f"{k.lower()}:{v.lower()}" for k, v in resp.headers.items()]
    raw_headers = getattr(getattr(resp, "raw", None), "headers", None)
    if raw_headers is not None and hasattr(raw_headers, "get_all"):
        for cookie in raw_headers.get_all("Set-Cookie"):
            header_parts.append(f"set-cookie:{cookie.lower()}")
    header_blob = " ".join(header_parts)

    # Fast header/provider check first so we don't pay BeautifulSoup cost unnecessarily.
    for provider, markers in PROVIDER_MARKERS.items():
        if any(marker in header_blob for marker in markers):
            return {
                "protected": True,
                "provider": provider,
                "status_code": resp.status_code,
                "reason": "header_signature",
                "message": PROTECTION_WARNING_MESSAGE,
            }

    raw_html = (resp.text or "")[:16000]
    if resp.status_code not in (403, 429, 503) and not _FAST_CHALLENGE_RE.search(raw_html):
        return {
            "protected": False,
            "provider": None,
            "status_code": resp.status_code,
            "reason": "clear",
            "message": None,
        }

    soup = BeautifulSoup(raw_html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text_blob = " ".join(soup.get_text(" ").lower().split())[:4000]
    combined = f"{header_blob} {text_blob}"

    for provider, markers in PROVIDER_MARKERS.items():
        if any(marker in combined for marker in markers):
            return {
                "protected": True,
                "provider": provider,
                "status_code": resp.status_code,
                "reason": "header_or_challenge_signature",
                "message": PROTECTION_WARNING_MESSAGE,
            }

    if resp.status_code in (403, 429, 503) or any(phrase in text_blob for phrase in CHALLENGE_PHRASES):
        return {
            "protected": True,
            "provider": "WAF / Challenge",
            "status_code": resp.status_code,
            "reason": "status_or_challenge_text",
            "message": PROTECTION_WARNING_MESSAGE,
        }

    return {
        "protected": False,
        "provider": None,
        "status_code": resp.status_code,
        "reason": "clear",
        "message": None,
    }
