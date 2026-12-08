"""SYNTHETIC SECURE CRYPTOGRAPHY FIXTURE (Python)."""
import hashlib
import os
import secrets
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes


def derive_subkey(master_ikm: bytes, salt: bytes, context_info: bytes) -> bytes:
    """Derive a 256-bit key using HKDF-SHA256 from high-entropy keying material."""
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        info=context_info,
    )
    return hkdf.derive(master_ikm)


def encrypt_aead(key: bytes, plaintext: bytes, associated_data: bytes) -> tuple[bytes, bytes]:
    """Encrypt with AES-256-GCM and a fresh 96-bit OS CSPRNG nonce."""
    if len(key) != 32:
        raise ValueError("AES-256-GCM requires a 32-byte key.")
    nonce = secrets.token_bytes(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, associated_data)
    return nonce, ciphertext


def decrypt_aead(key: bytes, nonce: bytes, ciphertext: bytes, associated_data: bytes) -> bytes:
    """Decrypt and authenticate AES-256-GCM ciphertext."""
    return AESGCM(key).decrypt(nonce, ciphertext, associated_data)


def hash_password_scrypt_stdlib(password: str) -> tuple[bytes, bytes]:
    """Standard-library memory-hard password derivation fallback (prefer argon2-cffi Argon2id)."""
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=2**16, r=8, p=1, dklen=32)
    return salt, digest
