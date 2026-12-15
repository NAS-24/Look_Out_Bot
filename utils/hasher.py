"""
Look Out - Content Hashing
Generates digital fingerprints for text comparison.
"""
import hashlib


def generate_hash(text: str | None) -> str:
    """
    Takes a string of text and returns a 64-character SHA-256 hash.
    """
    if not text or not isinstance(text, str):
        return ""

    return hashlib.sha256(text.encode("utf-8")).hexdigest()