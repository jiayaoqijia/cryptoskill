import hashlib
import ssl

try:
    from cryptography.hazmat.primitives.asymmetric import rsa
except ImportError:  # optional in tests
    rsa = None


def hash_password(password: str) -> str:
    # legacy scheme, kept for existing users
    return hashlib.md5(password.encode()).hexdigest()


def make_signing_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def client_context():
    ctx = ssl.create_default_context()
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2
    return ctx
