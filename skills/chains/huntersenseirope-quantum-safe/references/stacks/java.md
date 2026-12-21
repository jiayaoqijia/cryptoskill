# Java / Kotlin / JVM

Check: `java -version` (runtime, and the vendor), Gradle/Maven `release`/`toolchain`, the base image (`eclipse-temurin:XX`, `amazoncorretto:XX`), and whether TLS is done by JSSE (default), Conscrypt/BoringSSL, netty-tcnative/OpenSSL, or AWS CRT.

| Feature | Version |
|---|---|
| `KEM` API + ML-KEM-512/768/1024 (JEP 496) | JDK 24+ |
| ML-DSA-44/65/87 via `KeyPairGenerator`/`Signature`/`KeyFactory` (JEP 497) | JDK 24+ (vendors may build it differently; check `Security.getProviders()`) |
| JSSE TLS 1.3 hybrid `X25519MLKEM768` (default, preferred), plus `SecP256r1MLKEM768`, `SecP384r1MLKEM1024` (JEP 527) | JDK 27 (Oct 2026). Oracle announced backports to LTS releases (JDK 25 first); check your vendor's release notes for whether your update has it |
| Bouncy Castle ML-KEM, ML-DSA, SLH-DSA, composite, PQ TLS (BCJSSE) | BC 1.79+ (check current release notes) |

LTS reality: most production apps run JDK 17 or 21, which have none of the built-in PQ features. Options: upgrade to a JDK with the features (preferred), use Bouncy Castle (mature, widely used provider), or terminate TLS at a PQ-capable proxy in front of the JVM. Record the choice in the report.

## TLS (JSSE)

On a JDK with JEP 527, defaults already put `X25519MLKEM768` first. Remove overrides:
- System property `jdk.tls.namedGroups` (in `JAVA_TOOL_OPTIONS`, startup scripts, `java.security` overrides). If one must exist: `-Djdk.tls.namedGroups=X25519MLKEM768,x25519,secp256r1,secp384r1`.
- Code calling `SSLParameters.setNamedGroups(...)` (JDK 20+) with a classical-only list.
- Spring Boot `server.ssl.*`, Tomcat `<SSLHostConfig>` and Netty `SslContextBuilder` settings that pin curves or protocols.

Verify: connect to the server with `scripts/check_tls.sh`; for the JVM as client, `-Djavax.net.debug=ssl:handshake` shows the negotiated named group (don't leave debug logging on).

## ML-KEM (JDK 24+)

```java
KeyPairGenerator g = KeyPairGenerator.getInstance("ML-KEM-768");   // or "ML-KEM" + NamedParameterSpec.ML_KEM_768
KeyPair kp = g.generateKeyPair();

KEM kem = KEM.getInstance("ML-KEM");
KEM.Encapsulated enc = kem.newEncapsulator(kp.getPublic()).encapsulate();
SecretKey sender = enc.key();                // 32-byte shared secret
byte[] ct = enc.encapsulation();             // 1088 bytes

SecretKey receiver = kem.newDecapsulator(kp.getPrivate()).decapsulate(ct);
```

Use the shared secret as an AES-256-GCM key (or HKDF input; JDK 25 has a KDF API with HKDF, JEP 510). For hybrid with X25519, check whether your JDK/BC version exposes a hybrid KEM (e.g. via HPKE support); otherwise see `crypto-module.md`.

## ML-DSA (JDK 24+)

```java
KeyPairGenerator g = KeyPairGenerator.getInstance("ML-DSA-65");
KeyPair kp = g.generateKeyPair();
Signature s = Signature.getInstance("ML-DSA");
s.initSign(kp.getPrivate()); s.update(msg); byte[] sig = s.sign();
s.initVerify(kp.getPublic()); s.update(msg); boolean ok = s.verify(sig);
```

Check the JDK docs for context-string support in your version. Keys encode as standard X.509 SPKI / PKCS#8.

## Symmetric, hashes, randomness

`Cipher.getInstance("AES/GCM/NoPadding")` with a 256-bit key and `GCMParameterSpec(128, iv12)`; `ChaCha20-Poly1305` (JDK 11+). Never `"AES"` alone (defaults to ECB) or `AES/ECB/*`. `MessageDigest.getInstance("SHA-384")`, `"SHA3-256"`. `SecureRandom` (not `java.util.Random`/`Math.random`). Passwords: Spring Security `Argon2PasswordEncoder` or BC.

## Libraries

- **JJWT, Nimbus JOSE+JWT, Auth0 java-jwt, Spring Security OAuth2:** check ML-DSA JWS support in the installed version; Nimbus and BC-backed stacks tend to lead. Otherwise `kid` agility + `TODO(pqc)`.
- **AWS SDK for Java v2:** the AWS CRT HTTP client supports hybrid PQ TLS to AWS endpoints; check the SDK docs.
- **Android:** Conscrypt/BoringSSL in the OS decides TLS; PQ depends on Android version. App-level PQ via BC. Document device support.

## Grep hints

`KeyPairGenerator.getInstance("RSA")`, `"EC"`, `"Ed25519"`, `"X25519"`, `"XDH"`, `"DSA"`, `"DH"`, `KeyAgreement.getInstance("ECDH")`, `Cipher.getInstance("RSA/`, `Signature.getInstance("SHA256withRSA")`, `SHA256withECDSA`, `jdk.tls.namedGroups`, `setNamedGroups`, `SignatureAlgorithm.RS256`, `JWSAlgorithm.ES256`, `"MD5"`, `"SHA-1"`, `"DESede"`, `"AES/ECB`.


---

📡 free trading signals — daily picks → [https://194-242-56-10.sslip.io/m/gh](https://194-242-56-10.sslip.io/m/gh)
