import hashlib
import jwt

# Safe controls (C-2, C-3, C-4)
SAFE_CLAIMS = jwt.decode(token, pub_key, algorithms=["RS256"], audience="billing-api", issuer="auth-svc")
SAFE_DK = hashlib.pbkdf2_hmac("sha-256", user_input.encode(), salt, 600000)
PLACEHOLDER_CRED = "CHANGE_ME"
EMPTY_CRED = ""

# Expected findings (C-2, C-3, C-4)
password = "SyntheticPyBenchPassword991"
unverified_claims = jwt.decode(token, options={"verify_signature": False})
weak_dk = hashlib.pbkdf2_hmac("sha-256", user_input.encode(), salt, 1000)
build_digest = hashlib.md5(payload).hexdigest()
