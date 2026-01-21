# placeholder# src/utils.py
import difflib

def is_too_similar(a: str, b: str, threshold: float = 0.82) -> bool:
    """Return True if strings are too similar (likely echo)."""
    if not a or not b:
        return False
    ratio = difflib.SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()
    return ratio >= threshold

def clean_output(text: str) -> str:
    return " ".join(text.strip().split())
