"""
Look Out - DOM Sanitization
Strips noisy HTML tags to prevent false-positive diffs.
"""
import re
from bs4 import BeautifulSoup

MAX_RAW_HTML_CHARS = 1_200_000  # ~1.2 MB text cap to protect memory & CPU on huge pages

NOISY_TAGS = [
    "script", "style", "noscript", "nav", "footer", "aside",
    "header", "svg", "form", "meta", "link", "iframe", "path",
    "template", "canvas",
]

_WAF_CHALLENGE_RE = re.compile(
    r"(checking your browser|just a moment|cf-browser-verification|attention required! \| cloudflare|"
    r"datadome|px-captcha|perimeterx|incapsula|akamai bot manager|enable javascript and cookies|"
    r"access denied.*reference #|request unsuccessful)",
    re.IGNORECASE,
)


def is_waf_challenge_html(raw_html: str | None) -> bool:
    """Fast pre-check to skip full BeautifulSoup DOM parsing on obvious bot/WAF interstitials."""
    if not raw_html or not isinstance(raw_html, str):
        return False
    sample = raw_html[:16_000]
    return bool(_WAF_CHALLENGE_RE.search(sample))


def sanitize_html(raw_html: str | None, skip_on_waf: bool = False) -> str:
    """
    Takes raw HTML, rips out irrelevant structural tags while keeping button text,
    normalizes whitespace, and returns a clean, space-separated text string.
    """
    if not raw_html or not isinstance(raw_html, str):
        return ""

    if skip_on_waf and is_waf_challenge_html(raw_html):
        return ""

    bounded_html = raw_html[:MAX_RAW_HTML_CHARS]
    soup = BeautifulSoup(bounded_html, "html.parser")

    # Remove hidden elements and noisy structural tags before unwrapping buttons.
    for hidden in soup.find_all(attrs={"hidden": True}):
        hidden.decompose()

    for tag in soup(NOISY_TAGS):
        tag.decompose()

    # Preserve visible button text (e.g. "Add to cart", "Notify me", "Apply now")
    # by unwrapping the <button> tag rather than destroying its contents.
    for button in soup.find_all("button"):
        button.unwrap()

    clean_text = soup.get_text(separator=" ", strip=True)
    clean_text = re.sub(r"\s+", " ", clean_text)

    return clean_text.strip()
