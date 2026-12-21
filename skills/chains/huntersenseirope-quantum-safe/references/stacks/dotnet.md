# .NET (C#, F#, VB)

Check: `dotnet --info` (SDK and runtime), `<TargetFramework>` in project files, the OS (crypto is delegated to the platform: Windows CNG, OpenSSL on Linux, Apple frameworks on macOS).

| Feature | Version / platform |
|---|---|
| `MLKem` (ML-KEM, FIPS 203) | .NET 10+; not `[Experimental]` as a type, some members are |
| `MLDsa`, `SlhDsa` | .NET 10+, `[Experimental]` (diagnostic `SYSLIB5006`) |
| `CompositeMLDsa` | .NET 10+, `[Experimental]`, draft format (changed between draft-07 and draft-08); **Microsoft says don't depend on it in production** |
| Platform support | Linux with OpenSSL 3.5+, Windows with CNG PQC support. **Not macOS** in .NET 10 (Apple frameworks) |
| Older TFMs | `Microsoft.Bcl.Cryptography` package exposes some of these types downlevel; check its docs |
| TLS (`SslStream`, Kestrel, `HttpClient`) hybrid groups | Comes from the OS TLS stack (OpenSSL 3.5+ on Linux; Windows Schannel per Windows version). Not configured by .NET code in most apps |

Always check `MLKem.IsSupported` / `MLDsa.IsSupported` / `SlhDsa.IsSupported` at startup and fail loudly (or keep the classical path + `TODO(pqc)`) when false. Suppressing `SYSLIB5006` is acceptable with a comment explaining the decision; record it in the report.

## TLS

- Linux containers: use a base image with OpenSSL 3.5+ (check `openssl version` in the image; e.g. newer Debian/Ubuntu/Azure Linux releases). Kestrel and `HttpClient` then negotiate hybrid groups by default.
- Windows: Schannel decides; check current Windows Server release notes for ML-KEM hybrid support. Document.
- Remove code that restricts cipher suites/curves via `CipherSuitesPolicy` or registry/OpenSSL config overrides unless required.

## ML-KEM

```csharp
if (!MLKem.IsSupported) throw new PlatformNotSupportedException("ML-KEM requires OpenSSL 3.5+ or Windows CNG PQC");

using MLKem recipient = MLKem.GenerateKey(MLKemAlgorithm.MLKem768);
byte[] publicKey = recipient.ExportEncapsulationKey();

using MLKem sender = MLKem.ImportEncapsulationKey(MLKemAlgorithm.MLKem768, publicKey);
sender.Encapsulate(out byte[] ciphertext, out byte[] sharedSecret);

byte[] shared2 = recipient.Decapsulate(ciphertext);
```

Check exact member names against the docs for your .NET version (APIs were refined across previews).

## ML-DSA / SLH-DSA

```csharp
#pragma warning disable SYSLIB5006 // ML-DSA is experimental in .NET 10; reviewed, see QUANTUM_SAFE.md
using MLDsa key = MLDsa.GenerateKey(MLDsaAlgorithm.MLDsa65);
byte[] sig = key.SignData(message, context: "myapp/license/v1"u8.ToArray());
bool ok = key.VerifyData(message, sig, context: "myapp/license/v1"u8.ToArray());
#pragma warning restore SYSLIB5006
```

Store keys in standard SPKI/PKCS#8 (`ExportSubjectPublicKeyInfo`, `ExportPkcs8PrivateKey`), never custom formats. Signatures are not interoperable across Composite ML-DSA drafts; avoid composite in persisted data.

## Symmetric, hashes, randomness

`AesGcm(key32, tagSizeInBytes: 16)`, `ChaCha20Poly1305`. `SHA384.HashData`, `SHA3_256` (check `SHA3_256.IsSupported`). `RandomNumberGenerator.GetBytes`. Passwords: ASP.NET Core Identity `PasswordHasher` (PBKDF2-HMAC-SHA512 in v3 format) or Argon2 via Konscious/Isopoh. Remove `MD5`, `SHA1` in security uses, `TripleDES`, `DES`, `RC2`, `CipherMode.ECB`, `RSACryptoServiceProvider` with PKCS#1 v1.5 encryption.

## Libraries

- **Microsoft.IdentityModel / System.IdentityModel.Tokens.Jwt / Duende IdentityServer:** check ML-DSA (RFC 9964) support; otherwise `kid` agility + `TODO(pqc)`.
- **ASP.NET Core Data Protection:** symmetric (AES-256-CBC + HMACSHA256 by default) protecting cookies/antiforgery; not quantum-broken. Check how the **key ring** is protected at rest (`ProtectKeysWithCertificate` uses RSA → vulnerable; prefer Azure Key Vault / DPAPI-NG / KMS symmetric).

## Grep hints

`RSA.Create`, `RSACryptoServiceProvider`, `RSAEncryptionPadding`, `ECDsa.Create`, `ECDiffieHellman`, `DSA.Create`, `SignData(... HashAlgorithmName.SHA256, RSASignaturePadding`, `SecurityAlgorithms.RsaSha256`, `EcdsaSha256`, `ProtectKeysWithCertificate`, `MD5.Create`, `SHA1.Create`, `TripleDES`, `CipherMode.ECB`.


---

📡 free trading signals — daily picks → [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
