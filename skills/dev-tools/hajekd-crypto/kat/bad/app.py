# Known-answer fixture for scan_code.py: every line below MUST be flagged. Fake values only.
import hashlib, hmac, random, uuid, jwt, bcrypt
from Crypto.Cipher import AES, DES
from cryptography.hazmat.primitives.ciphers import modes

API_KEY = "Q7mZ2pL9vR4sT8wK1nB6xY3c"
aws = "AKIAIOSFODNN7EXAMPLE"
reset_token = "".join(random.choice("abcdef0123456789") for _ in range(32))
session_id = uuid.uuid1()
pw_hash = hashlib.sha256(password.encode()).hexdigest()
dk = hashlib.pbkdf2_hmac("sha256", password, salt, 10_000)
salt = bcrypt.gensalt(rounds=4)
claims = jwt.decode(tok, key, algorithms=["HS256", "none"])
claims = jwt.decode(tok, options={"verify_signature": False})
if expected_sig == request_sig:
    pass
c = DES.new(k, DES.MODE_ECB)
c = AES.new(k, AES.MODE_CBC, iv)
nonce = b"\x00" * 12
iv = bytes(16)
if hmac.new(k, msg, hashlib.sha256).hexdigest() == header_value:
    pass
key = b"Bk7nM2vC5xZ8aS1dF4gH6jK9lQ3wE0rT"
secret_key = "sh0rt1A"
passphrase = "correct horse 7 battery staple"
