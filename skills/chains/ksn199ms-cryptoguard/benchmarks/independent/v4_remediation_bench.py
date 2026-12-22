import jwt as j
from jwt import encode
from hmac import new

# Safe local shadowed function must NOT trigger hmac.new rule (V4-M2)
def build_wrapper():
    def new(a, b, c):
        return (a, b, c)
    return new(b"short", b"msg", "sha256")

# Expected findings (V4-H1, V4-M2)
tuple_tokens = (
    j.encode({"sub": "user1"}, "short1", algorithm="HS256"),
    j.encode({"sub": "user2"}, "short2", algorithm="HS256"),
)
unaliased_tok = encode({"sub": "u3"}, "short3", algorithm="HS256")
unaliased_mac = new(b"shortkey", b"payload", "sha256")
