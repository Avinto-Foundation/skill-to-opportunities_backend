"""Helpers for matching skill names, so "ReactJS" and "react " count as one skill."""


def normalize(text: str) -> str:
    """Trims spaces, collapses repeated spaces and lowercases the text."""
    return " ".join((text or "").split()).lower()
