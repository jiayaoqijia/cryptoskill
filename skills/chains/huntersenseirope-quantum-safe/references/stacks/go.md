# Go

Check: `go version` and the `go` / `toolchain` lines in `go.mod`. The `go` line also controls GODEBUG defaults: a module declaring an older `go` version gets older TLS defaults even on a new toolchain.

| Feature | Version |
|---|---|
| `crypto/tls` `X25519MLKEM768` on by default | Go 1.24+ |
| `crypto/mlkem` (ML-KEM-768/1024) | Go 1.24+ |
| `crypto/tls` `SecP256r1MLKEM768`, `SecP384r1MLKEM1024` on by default; `crypto/hpke` (RFC 9180, incl. PQ hybrid KEMs); `crypto/mlkem/mlkemtest` | Go 1.26+ |
| `crypto/mldsa`; ML-DSA in `crypto/x509` and TLS 1.3 signature schemes | Go 1.27+ |
| `golang.org/x/crypto/ssh` `mlkem768x25519-sha256` | recent x/crypto |

FIPS 140-3 mode (`GOFIPS140`): some newer packages (e.g. `crypto/mldsa` in the v1.26 FIPS module) return errors. Check before relying on them in FIPS builds.

## TLS

Best: don't set `CurvePreferences`. If the code sets it, put PQ first:

```go
cfg := &tls.Config{
    MinVersion: tls.VersionTLS12,
    // nil CurvePreferences = Go defaults (PQ hybrid first). If you must set it:
    CurvePreferences: []tls.CurveID{tls.X25519MLKEM768, tls.X25519, tls.CurveP256},
}
```

Remove `GODEBUG=tlsmlkem=0` / `tlssecpmlkem=0` (env, `//go:debug` directives, `godebug` block in `go.mod`) unless there's a documented interop reason. Bump the `go` line in `go.mod` to at least 1.24 so the defaults apply. `http.Client`, `grpc-go` and most drivers use `crypto/tls` defaults unless given a custom `tls.Config`; search for `tls.Config{`.

Verify in a test: `conn.ConnectionState().CurveID == tls.X25519MLKEM768` (field available in Go 1.25+), or run `scripts/check_tls.sh`.

## ML-KEM

```go
import "crypto/mlkem"

dk, err := mlkem.GenerateKey768()          // recipient
ek := dk.EncapsulationKey()                // publish ek.Bytes() (1184 bytes)
seed := dk.Bytes()                          // 64-byte seed; store this as the private key (secret!)

// sender
ekR, err := mlkem.NewEncapsulationKey768(pubBytes)
sharedKey, ciphertext := ekR.Encapsulate()  // 32-byte key, 1088-byte ciphertext

// recipient
dk2, err := mlkem.NewDecapsulationKey768(seed)
sharedKey2, err := dk2.Decapsulate(ciphertext)
```

For encrypt-to-public-key, prefer `crypto/hpke` (Go 1.26+) with a PQ hybrid KEM over hand-assembling ML-KEM + AEAD. Check `go doc crypto/hpke` for the exact suite constructors in your version.

## ML-DSA (Go 1.27+)

Use `crypto/mldsa`; check `go doc crypto/mldsa` for the API in your toolchain (key generation per parameter set, `Sign` with a context string option, `Verify`). Keys and signatures plug into `crypto.Signer`, `crypto/x509` and TLS 1.3. For Go < 1.27 there is no standard-library ML-DSA: upgrade, or `TODO(pqc)`; avoid unaudited third-party ML-DSA modules (pure-Go hobby implementations are common on pkg.go.dev).

## Symmetric and hashes

`crypto/aes` + `cipher.NewGCM` with 32-byte keys, or `golang.org/x/crypto/chacha20poly1305`. `crypto/sha512.New384()`, `crypto/sha3`. `crypto/rand` only (Go 1.24+ `rand.Text()` for tokens). Remove `crypto/md5`, `crypto/sha1`, `crypto/des`, `crypto/rc4` from security uses; `crypto/dsa` is deprecated.

## Grep hints

`rsa.EncryptOAEP`, `rsa.EncryptPKCS1v15`, `rsa.SignPKCS1v15`, `rsa.SignPSS`, `ecdsa.Sign`, `ed25519.Sign`, `ecdh.X25519()`, `ecdh.P256()`, `curve25519.`, `nacl/box`, `x509.CreateCertificate`, `jwt.SigningMethodRS256` (golang-jwt), `CurvePreferences`, `tlsmlkem`.
