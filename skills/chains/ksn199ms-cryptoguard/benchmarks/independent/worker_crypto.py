"""Independent Python benchmark (N6/N7 controls + mistakes)."""
import hashlib
import random
import secrets
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# Safe controls
etag = hashlib.md5(b"asset", usedforsecurity=False).hexdigest()
def custom_helper():
    def rand():
        return 1
    return rand()

def safe_seal(key: bytes, payload: bytes) -> bytes:
    return AESGCM(key).encrypt(secrets.token_bytes(12), payload, None)

# Unsafe cases
static_iv = b"1234567890abcdef"
weak_pwd_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
token_val = str(random.random())
