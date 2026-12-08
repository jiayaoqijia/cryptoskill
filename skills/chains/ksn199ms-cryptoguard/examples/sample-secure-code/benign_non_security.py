"""SYNTHETIC BENIGN / FALSE-POSITIVE CONTROL FIXTURE (Python).

Demonstrates non-cryptographic uses that static scanners may flag as suspected
patterns and that contextual code review should classify as informational/benign.
"""
import hashlib
import random


def compute_non_security_etag(payload_bytes: bytes) -> str:
    """Non-security HTTP cache ETag for static public assets (not integrity/auth)."""
    return hashlib.sha256(payload_bytes).hexdigest()[:16]


def pick_ui_confetti_color(palette: list[str]) -> str:
    """Non-security visual randomization; Mersenne Twister PRNG is completely benign here."""
    return random.choice(palette)
