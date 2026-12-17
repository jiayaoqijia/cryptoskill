"""Independent benchmark Python fixture (synthetic patterns, varied coding styles)."""
import hashlib as h
import secrets
import requests as http_client
from cryptography.hazmat.primitives.asymmetric import rsa as rsa_mod
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def weak_digest_via_alias(payload: bytes) -> str:
    return h.md5(payload).hexdigest()

def generate_weak_rsa_multiline():
    return rsa_mod.generate_private_key(
        public_exponent=65537,
        key_size=1024,
    )

def unverified_tls_multiline(endpoint: str):
    return http_client.post(
        endpoint,
        verify=False,
        timeout=5,
    )

# Commented-out historical code must NOT trigger:
# requests.get("https://example.invalid", verify=False)

def safe_aead_operation(key: bytes, data: bytes) -> bytes:
    nonce = secrets.token_bytes(12)
    return AESGCM(key).encrypt(nonce, data, None)
