"""SYNTHETIC VULNERABLE FIXTURE (Python) — DO NOT USE IN PRODUCTION."""
import hashlib
import random
import requests
from Crypto.Cipher import AES

# 1. Hardcoded synthetic encryption key (for static rule & review testing only)
SYNTHETIC_AES_KEY = b"SYNTHETIC_DEMO_KEY_32_BYTES_0000"


def encrypt_ecb_insecure(plaintext: bytes) -> bytes:
    cipher = AES.new(SYNTHETIC_AES_KEY, AES.MODE_ECB)
    return cipher.encrypt(plaintext)


def hash_password_insecure(password: str) -> str:
    return hashlib.md5(password.encode("utf-8")).hexdigest()


def generate_token_insecure() -> int:
    return random.randint(100000, 999999)


def fetch_unverified_tls(url: str):
    return requests.get(url, verify=False, timeout=5)
