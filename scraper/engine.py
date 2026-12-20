"""
Look Out - Headless Extraction Engine
Uses Playwright to render JavaScript and pull raw DOM content.
"""
import ipaddress
import socket
import time
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

BLOCKED_RESOURCE_TYPES = {"image", "media", "font", "stylesheet"}
DNS_CACHE_TTL_SECONDS = 60.0
_DNS_CACHE: dict[str, tuple[float, set[str]]] = {}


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


def _resolve_public_ips(hostname: str) -> set[str]:
    """Resolves hostname to IP strings using a short TTL cache."""
    now = time.monotonic()
    cached = _DNS_CACHE.get(hostname)
    if cached and cached[0] > now:
        return cached[1]

    addr_info = socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)
    resolved_ips = {item[4][0] for item in addr_info if item and item[4]}
    _DNS_CACHE[hostname] = (now + DNS_CACHE_TTL_SECONDS, resolved_ips)
    return resolved_ips


def _is_safe_navigation_url(target_url: str) -> bool:
    """Validates that a URL uses http/https and resolves only to public IP addresses."""
    parsed = urlparse(target_url)
    if parsed.scheme.lower() not in ("http", "https"):
        return False

    hostname = (parsed.hostname or "").strip().rstrip(".").lower()
    if not hostname or hostname == "localhost" or hostname.endswith(".localhost"):
        return False

    try:
        literal_ip = ipaddress.ip_address(hostname)
        return not _is_blocked_ip(str(literal_ip))
    except ValueError:
        pass

    try:
        resolved_ips = _resolve_public_ips(hostname)
    except socket.gaierror:
        return False

    if not resolved_ips:
        return False

    return all(not _is_blocked_ip(ip_str) for ip_str in resolved_ips)


def _handle_route(route):
    """Blocks requests targeting non-public IPs/schemes and skips heavy non-essential assets."""
    request = route.request
    if not _is_safe_navigation_url(request.url):
        print(f"  -> Scraper Security: Blocked navigation/request to disallowed URL: {request.url}")
        route.abort("failed")
        return

    if request.resource_type in BLOCKED_RESOURCE_TYPES:
        route.abort("aborted")
        return

    route.continue_()


def _is_waf_interstitial_html(raw_html: str) -> bool:
    """Detects common bot/WAF interstitials so retries aren't wasted on hard blocks."""
    if not raw_html:
        return True
    if len(raw_html) < 500:
        return True
    lower = raw_html[:24_000].lower()
    markers = (
        "click the button below to continue shopping",
        "not a robot",
        "cf-browser-verification",
        "attention required! | cloudflare",
        "datadome",
        "px-captcha",
        "perimeterx",
        "incapsula",
        "akamai bot manager",
        "enable javascript and cookies",
    )
    return any(marker in lower for marker in markers)


def fetch_html_with_status(url: str, max_retries: int = 2) -> dict:
    """
    Fetches HTML and classifies outcome so callers can distinguish WAF/bot blocks
    from dead targets or transient errors.
    """
    if not _is_safe_navigation_url(url):
        print(f"  -> Scraper Security: Rejected unsafe target URL before launch: {url}")
        return {"html": "", "status_code": None, "outcome": "blocked_ssrf"}

    raw_html = ""
    last_status = None
    outcome = "error"
    browser = None
    context = None

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                ],
            )
            context = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                ),
                viewport={"width": 1920, "height": 1080},
            )
            context.route("**/*", _handle_route)
            page = context.new_page()
            page.set_default_timeout(30000)

            for attempt in range(max_retries + 1):
                try:
                    response = page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    last_status = response.status if response else None

                    if last_status is not None and last_status >= 400:
                        print(f"  -> Scraper Warning: Target returned HTTP {last_status} (Attempt {attempt + 1})")
                        if last_status in (401, 403, 407, 429, 503):
                            outcome = "waf_blocked"
                        else:
                            outcome = "http_error"

                        retryable = last_status == 429 or last_status >= 500
                        if retryable and attempt < max_retries:
                            time.sleep(2 * (attempt + 1))
                            continue
                        print("  -> Scraper Error: Stopping on non-retryable or exhausted HTTP error.")
                        raw_html = ""
                        break

                    page.wait_for_timeout(2000)
                    raw_html = page.content()

                    if _is_waf_interstitial_html(raw_html):
                        print(f"  -> Scraper Warning: Interstitial or bot-check detected (Attempt {attempt + 1})")
                        outcome = "waf_blocked"
                        if attempt < max_retries:
                            time.sleep(2 * (attempt + 1))
                            continue
                        print("  -> Scraper Error: Max retries reached on interstitial.")
                        raw_html = ""
                        break

                    outcome = "ok"
                    break

                except Exception as exc:
                    print(f"  -> Engine Exception: Failed to fetch {url}. Reason: {exc} (Attempt {attempt + 1})")
                    outcome = "network_error"
                    if attempt < max_retries:
                        time.sleep(2 * (attempt + 1))
                    else:
                        raw_html = ""
                        break
    finally:
        for closer in (
            lambda: context.close() if context else None,
            lambda: browser.close() if browser else None,
        ):
            try:
                closer()
            except Exception:
                pass

    return {"html": raw_html, "status_code": last_status, "outcome": outcome}


def fetch_html(url: str, max_retries: int = 2) -> str:
    """
    Fetches the HTML of a page using a headless browser.
    Preserves backward compatibility with callers expecting a raw HTML string.
    """
    result = fetch_html_with_status(url, max_retries=max_retries)
    return result["html"]
