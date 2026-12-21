# Python

Check: `python -c "import ssl, sys; print(sys.version); print(ssl.OPENSSL_VERSION)"` and `python -c "import cryptography; print(cryptography.__version__)"`. Also check the OpenSSL the `cryptography` wheel uses: `python -c "from cryptography.hazmat.backends.openssl.backend import backend; print(backend.openssl_version_text())"`.

| Feature | Version |
|---|---|
| `ssl` hybrid TLS by default | Python linked against OpenSSL 3.5+ (python.org builds/distro/container image decide) |
| `ssl.SSLContext.set_groups()` / `get_groups()` (multiple groups, PQ) | Python 3.15+ |
| pyca/cryptography ML-KEM, ML-DSA | 47.0 (AWS-LC/BoringSSL builds), 48.0+ with OpenSSL 3.5+ (incl. official wheels) |
| pyca/cryptography ML-DSA external-mu (`sign_mu`), KEM `enc_length()` | 49.0+ |
| pyca/cryptography SLH-DSA | not yet (as of 49.x); check changelog |

## TLS

`ssl.create_default_context()` and libraries built on it (`requests`/`urllib3`, `httpx`, `aiohttp`, `asyncpg`, `psycopg`) inherit OpenSSL's default groups. With OpenSSL 3.5+, that's PQ hybrid first. So:

- Upgrade the base image / Python build so `ssl.OPENSSL_VERSION` is 3.5+. (Debian/Ubuntu/Alpine releases differ; check inside the container.)
- Remove code that narrows groups: `ctx.set_ecdh_curve("prime256v1")` overrides the defaults with a single classical curve. On 3.15+ use `ctx.set_groups("X25519MLKEM768:X25519:prime256v1")` if you must set a list; otherwise delete the call.
- `uvicorn`/`gunicorn`/`hypercorn` terminating TLS use `ssl` too; usually TLS is terminated at a proxy instead (see `infrastructure.md`).

## ML-KEM / ML-DSA with pyca/cryptography (48+)

Module names are under `cryptography.hazmat.primitives.asymmetric` (`mlkem`, `mldsa`). Check the installed version's docs for the exact class names (e.g. `MLKEM768PrivateKey.generate()`, `public_key().encrypt()` → `(shared_secret, ciphertext)`, `private_key.decrypt(ciphertext)`; `MLDSA65PrivateKey.generate()`, `.sign(data, context=...)`, `public_key().verify(sig, data, ...)`). Always guard availability:

```python
from cryptography.exceptions import UnsupportedAlgorithm

try:
    from cryptography.hazmat.primitives.asymmetric import mldsa
    key = mldsa.MLDSA65PrivateKey.generate()
except (ImportError, UnsupportedAlgorithm):
    raise RuntimeError("ML-DSA unavailable: need cryptography>=48 linked to OpenSSL>=3.5")
```

Pin `cryptography>=48` in requirements/pyproject when you rely on it, and add a startup or test check that fails loudly if the backend lacks PQ (the Python package may be new while a distro-built wheel links an old OpenSSL).

Don't use `pqcrypto`, `kyber-py`, `dilithium-py` or similar pure-Python or unmaintained packages in production. Some are explicitly educational. `liboqs-python` is for prototyping only.

## Symmetric and hashes

`cryptography.hazmat.primitives.ciphers.aead.AESGCM(key)` with `AESGCM.generate_key(bit_length=256)`, or `ChaCha20Poly1305`. `hashlib.sha384`, `hashlib.sha3_256`. `secrets.token_bytes()` / `secrets.token_urlsafe()` for randomness, never `random`. Passwords: `argon2-cffi` (`PasswordHasher`). Remove `hashlib.md5`/`sha1` from security uses (`usedforsecurity=False` marks legitimate non-security uses), and `pycrypto` (dead) in favor of `cryptography` or `pycryptodome`.

## Frameworks and libraries

- **Django:** `SECRET_KEY` signing is HMAC (fine). Password hashers: prefer `Argon2PasswordHasher`. Check `django-cryptography`/`django-fernet-fields`: Fernet is AES-128-CBC+HMAC-SHA256 (not quantum-broken; Fernet keys aren't wrapped by RSA). New code: AES-256-GCM via the crypto module.
- **PyJWT / python-jose / Authlib / joserfc:** check ML-DSA support in the installed version (RFC 9964 algorithms); otherwise `kid`-based agility + `TODO(pqc)`.
- **Paramiko / AsyncSSH:** check supported KEX lists for `mlkem768x25519-sha256`/`sntrup761x25519-sha512`; document gaps.
- **boto3/botocore:** TLS to AWS uses Python `ssl` → OpenSSL version decides PQ.

## Grep hints

`rsa.generate_private_key`, `padding.OAEP`, `padding.PKCS1v15`, `ec.generate_private_key`, `ec.ECDH`, `X25519PrivateKey`, `Ed25519PrivateKey`, `dsa.generate_private_key`, `from Crypto.PublicKey import RSA`, `PKCS1_OAEP`, `nacl.public.Box`, `SealedBox`, `jwt.encode(..., algorithm="RS256")`, `set_ecdh_curve`, `hashlib.md5`, `hashlib.sha1`, `DES3`, `ARC4`, `MODE_ECB`.


---

📡 daily picks: [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
