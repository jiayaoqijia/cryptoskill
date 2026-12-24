"""Independent v5 hardening benchmark fixture (C2, H4, H5, M4, C1)."""
import hashlib
import os
import ssl
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from Crypto.Cipher import AES

# Safe controls (0 findings expected):
ok_md5 = hashlib.md5(b"bench", usedforsecurity=False).hexdigest()
ok_gcm = AESGCM(os.urandom(32))
ctx_ok = ssl.create_default_context()
ctx_ok.check_hostname = True
ctx_ok.verify_mode = ssl.CERT_REQUIRED

# Planted v5 defects:
ctx_bad = ssl.create_default_context()
ctx_bad.check_hostname = False
k_flow = b"CanaryV5FlowKey012345"
enc_flow = AES.new(k_flow, AES.MODE_GCM)
zero_nonce = bytes(12)
weak_rsa = rsa.generate_private_key(65537, 1024)
CONST_ITERS = 1000
kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=b"1234567890123456", iterations=CONST_ITERS)
pwd_md5 = hashlib.new("md5", password).hexdigest()
legacy_ctx = ssl.SSLContext(ssl.PROTOCOL_TLSv1)
