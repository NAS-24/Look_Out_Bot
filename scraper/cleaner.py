"""
Look Out - DOM Sanitization
Strips noisy HTML tags to prevent false-positive diffs.
"""
import re
from bs4 import BeautifulSoup

MAX_RAW_HTML_CHARS = 2_000_000  # ~2 MB text cap to protect memory on huge pages

NOISY_TAGS = [
    "script", "style", "noscript", "nav", "footer", "aside",
    "header", "svg", "form", "meta", "link", "iframe", "path",
]


def sanitize_html(raw_html: str | None) -> str:
    """
    Takes raw HTML, rips out irrelevant structural tags while keeping button text,
    normalizes whitespace, and returns a clean, space-separated text string.
    """
    if not raw_html or not isinstance(raw_html, str):
        return ""

    bounded_html = raw_html[:MAX_RAW_HTML_CHARS]
    soup = BeautifulSoup(bounded_html, "html.parser")

    # Preserve visible button text (e.g. "Add to cart", "Notify me", "Apply now")
    # by unwrapping the <button> tag rather than destroying its contents.
    for button in soup.find_all("button"):
        button.unwrap()

    # Remove hidden elements and noisy structural tags that don't represent page state.
    for hidden in soup.find_all(attrs={"hidden": True}):
        hidden.decompose()

    for tag in soup(NOISY_TAGS):
        tag.decompose()

    clean_text = soup.get_text(separator=" ", strip=True)
    clean_text = re.sub(r"\s+", " ", clean_text)

    return clean_text.strip()