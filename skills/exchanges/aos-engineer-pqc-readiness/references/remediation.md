# Remediation recipes

What to change, per stack, and how to verify it. Read the section for the stack in front of
you; skip the rest.

## Contents

1. Rules that apply to every change
2. Change tiers (what implement mode may do without asking)
3. Capability floors: which version first supports what
4. TLS servers and proxies: nginx, Apache, HAProxy, Envoy, cloud load balancers
5. TLS in application code: Go, Node.js, Python, Java, .NET, Rust
6. SSH
7. IPsec and VPN
8. Certificates and PKI
9. Code and artifact signing
10. Tokens (JWT, JOSE, SAML)
11. Crypto agility and key custody
12. Observability: logging what is negotiated (action 6 from inside the repo)
13. Compatibility risks to state in every plan

## 1. Rules that apply to every change

- **Verify before you write.** PQC support moved fast through 2025 and 2026 and is still
  moving. The floors below were checked against primary sources in December 2026; lines marked
  [VERIFY] were not confirmed. Before a version claim goes into a plan or a commit, check the
  vendor's release notes for the exact version in the repo (search or fetch the official page
  when you can) and cite it. When you cannot check, write "unverified" next to the claim. A
  config directive the installed version does not understand fails at startup, in production.
- **Hybrid first outside NSS.** A hybrid group (X25519MLKEM768) keeps classical security if the
  new algorithm or its implementation fails. Use hybrids for the `general` profile. For `nss`,
  the target is the CNSA 2.0 profile for that protocol; the advisory allows hybrid "if needing
  a hybrid key exchange", per RFC 10024.
- **Add before you remove.** Put the post-quantum option first in preference and keep a
  classical fallback until telemetry shows nobody needs it. Verifiers learn a new signature
  algorithm before any signer switches. Trust anchors ship before the certificates that chain
  to them.
- **Library algorithms only.** Use ML-KEM and ML-DSA from a maintained library or runtime
  (OpenSSL, the Go standard library, the JDK, BoringSSL, AWS-LC, Bouncy Castle). Never
  implement a primitive, never copy a reference implementation into the repo, never invent a
  combiner for a hybrid.
- **Configuration is not rotation.** Changing a key size in code changes the next key
  generated. Existing keys, certificates, and tokens stay as they are until someone rotates
  them. Say this in the change record every time.
- **Do not weaken to fit.** If a peer cannot meet the new settings, that peer goes in the
  mitigation register. Do not re-enable a deprecated option to make a test pass.

## 2. Change tiers

| Tier | What | Implement mode |
|---|---|---|
| A | Additive or removal of long-deprecated options, inside the repo, covered by the repo's own checks: put a PQ hybrid group first while keeping classical fallback; raise new-key sizes for dev and test certificates; remove TLS 1.0/1.1, SSLv3, RC4, 3DES, export suites, IKE groups 22 to 24; add negotiated-protocol logging; delete a hardcoded curve so the runtime default applies (only when the runtime meets the floor); give an algorithm one home (a constants module) with no behavior change; add an algorithm or version field to new records; raise a length validator's maximum | Do it, verify, record |
| B | Can break a peer the repo does not control or needs a coordinated rollout: dropping TLS 1.2; removing classical groups; changing a token or document signing algorithm; changing key type or size for an identity others have pinned; runtime, base image, or major library upgrades; turning verification back on where a peer presents a bad certificate; schema migrations that widen a field; replacing hand-rolled cryptography where stored data depends on it; replacing a hardcoded key with a lookup the deployment must supply; changing a pin set | Show the exact change and its blast radius, get a yes, then do it |
| C | Outside the repo or irreversible: issuing or rotating production keys and certificates, standing up a CA, re-signing released artifacts, vendor and firmware updates, network isolation, deploying detection, purging a leaked key from history, moving keys into a KMS or HSM, boot and firmware keys on devices | Never. Write the work item with an owner |

When unsure which tier a change is, it is the higher one.

## 3. Capability floors

Checked December 2026 unless marked. "Meets the floor" means the capability exists, not that
it is switched on in this repo's configuration.

| Product | Floor | What arrives | Source to cite |
|---|---|---|---|
| OpenSSL | 3.5.0 | ML-KEM, ML-DSA, SLH-DSA; TLS 1.3 groups X25519MLKEM768, SecP256r1MLKEM768, SecP384r1MLKEM1024, MLKEM512/768/1024; default key shares become X25519MLKEM768 and X25519 | OpenSSL 3.5 release notes |
| Go | 1.24 | `crypto/mlkem` (ML-KEM-768 and 1024); `crypto/tls` offers X25519MLKEM768 by default when `CurvePreferences` is nil. 1.26 adds SecP256r1MLKEM768 and SecP384r1MLKEM1024 to the defaults [VERIFY against the final 1.26 notes] | go.dev release notes |
| Node.js | 22.20 on the 22 line; 24.5 to 24.7 on the 24 line [VERIFY: sources disagree on the exact 24.x] | Bundled OpenSSL 3.5, so X25519MLKEM768 is negotiated by default. The reliable check is `node -p process.versions.openssl` showing 3.5 or later | Node.js changelog |
| JDK | 24 for APIs; 27 for TLS | ML-KEM (JEP 496) and ML-DSA (JEP 497) in JDK 24. Hybrid TLS 1.3 key exchange (X25519MLKEM768 preferred by default, plus the two NIST-curve hybrids) is JEP 527 in JDK 27 [VERIFY that 27 is generally available] | openjdk.org JEP pages |
| OpenSSH | 9.9; default from 10.0 | `mlkem768x25519-sha256` added in 9.9 and the default in 10.0; `sntrup761x25519-sha512` available since 9.0. Clients from 10.1 warn when the key exchange is not post-quantum | openssh.com/pq.html |
| Bouncy Castle (Java) | 1.79 | ML-KEM, ML-DSA, SLH-DSA | Bouncy Castle release notes |
| pyca/cryptography | 47 to 48 [VERIFY which release fits the backend in use] | ML-KEM and ML-DSA modules; needs an AWS-LC, BoringSSL, or OpenSSL 3.5 backend | cryptography changelog |
| Python `ssl` | The linked OpenSSL decides | Hybrid groups come from OpenSSL 3.5 defaults. `SSLContext.set_groups` is new in Python 3.15 [VERIFY]; on older Pythons do not call `set_ecdh_curve`, which pins a single curve | docs.python.org ssl page |
| rustls | 0.23 with the aws-lc-rs provider [VERIFY the minor] | X25519MLKEM768 available; the `prefer-post-quantum` feature makes it first choice | rustls manual |
| .NET | 10 [VERIFY] | `MLKem`, `MLDsa`, `SlhDsa` classes; TLS groups still come from the OS | Microsoft Learn |
| nginx, HAProxy, Apache httpd | No floor of their own | They expose whatever groups the linked TLS library has. The fix is the base image, then the group list | `nginx -V`, `haproxy -vv` |
| AWS ALB and NLB | Policy names containing `PQ` (for example `ELBSecurityPolicy-TLS13-1-2-Res-PQ-2025-09`; NLB also has a TLS 1.3 only `...TLS13-1-3-PQ-2025-09`) | Hybrid ML-KEM key exchange, opt-in per listener. PQ and non-PQ policies cannot be mixed on one load balancer | AWS ELB security policy documentation |

Anything not in this table: look it up. Do not extrapolate from a neighbor.

## 4. TLS servers and proxies

Target for `general`: TLS 1.3 preferred, TLS 1.2 kept only for named clients that need it, a
hybrid group first, classical fallback behind it, weak options gone. Target for `nss`: TLS 1.3
with TLS_AES_256_GCM_SHA384 and ML-KEM-1024 (or SecP384r1MLKEM1024 where a hybrid is needed);
where that is unavailable, the CNSA 1.0 fallback: P-384, AES-256-GCM, SHA-384.

Remember the advisory's footnote: in TLS 1.3 the key exchange group is configured separately
from the cipher suite. Every recipe below has both.

### nginx (linked against OpenSSL 3.5 or later)

```nginx
ssl_protocols TLSv1.2 TLSv1.3;                       # TLSv1.3 alone once no client needs 1.2
ssl_ecdh_curve X25519MLKEM768:X25519:secp384r1;      # general: hybrid first, classical fallback
# nss leaning: ssl_ecdh_curve SecP384r1MLKEM1024:secp384r1;
ssl_ciphers ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384;   # TLS 1.2: CNSA 1.0 suites
ssl_conf_command Ciphersuites TLS_AES_256_GCM_SHA384;                    # TLS 1.3 suites
ssl_prefer_server_ciphers on;
```

Remove `ssl_dhparam` along with the DHE suites, or regenerate it at 3072 bits or more if DHE
must stay. Check: `nginx -V` for the OpenSSL version, `nginx -t` for syntax, then
`tls_probe.py` against a dev instance. A group name the linked library does not know makes
`nginx -t` fail, which is the safe failure.

### Apache httpd

```apache
SSLProtocol -all +TLSv1.2 +TLSv1.3
SSLOpenSSLConfCmd Groups X25519MLKEM768:X25519:secp384r1
SSLCipherSuite ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384
SSLCipherSuite TLSv1.3 TLS_AES_256_GCM_SHA384
```

Check: `httpd -V`, `apachectl configtest`.

### HAProxy

```
global
  ssl-default-bind-options ssl-min-ver TLSv1.2
  ssl-default-bind-curves X25519MLKEM768:X25519:secp384r1
  ssl-default-bind-ciphers ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384
  ssl-default-bind-ciphersuites TLS_AES_256_GCM_SHA384
```

Mirror the `ssl-default-server-*` settings for backend connections. Check: `haproxy -vv` for
the TLS library, `haproxy -c -f FILE`.

### Envoy, Istio, other proxies

Set `tls_minimum_protocol_version`, `cipher_suites`, and `ecdh_curves` in the TLS context.
Envoy uses BoringSSL, so group names and availability follow BoringSSL, not OpenSSL: check the
Envoy version's documentation for the accepted `ecdh_curves` values [VERIFY per version].

### Cloud load balancers, CDNs, API gateways

The change is a policy name in IaC. Read the provider's current policy table before choosing:
names encode protocol floor and whether hybrid PQ key exchange is on. For AWS ALB/NLB, the PQ
policies are opt-in and cannot share a load balancer with non-PQ policies, so plan the listener
set together. CloudFront, API Gateway, Azure Front Door and Application Gateway, and GCP SSL
policies each have their own minimum-version setting and their own PQ status [VERIFY in the
provider's documentation: do not assume parity].

## 5. TLS in application code

The best change is usually deletion: remove a hardcoded curve, cipher list, or version pin so a
runtime that meets the floor applies its own defaults, then set only the minimum version.

### Go

```go
cfg := &tls.Config{
    MinVersion: tls.VersionTLS13, // or VersionTLS12 while named clients need it
    // CurvePreferences left nil: Go 1.24+ offers X25519MLKEM768 first.
}
```

A non-nil `CurvePreferences` without a hybrid in it turns the hybrid off, on any Go version.
If the list must be explicit: `[]tls.CurveID{tls.X25519MLKEM768, tls.X25519, tls.CurveP384}`.
The `go` directive, the toolchain line, and the builder image must all meet the floor. For
application-level key establishment use `crypto/mlkem`; `GODEBUG=tlsmlkem=0` is the documented
way to switch the hybrid off when a peer breaks, which belongs in the rollback note.

### Node.js

```js
https.createServer({ key, cert, minVersion: "TLSv1.3" /* no ecdhCurve: 'auto' follows OpenSSL */ }, app);
```

If a list is needed: `ecdhCurve: "X25519MLKEM768:X25519:P-384"`. On a Node whose bundled
OpenSSL is older than 3.5 that string makes the server fail to start: upgrade the runtime
first (tier B), then change the config.

### Python

```python
ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
ctx.minimum_version = ssl.TLSVersion.TLSv1_3
```

Groups follow the linked OpenSSL. Remove `ssl.PROTOCOL_TLSv1_x` pins and `set_ecdh_curve`
calls. `verify=False` and `_create_unverified_context` are fix-now regardless of PQC.

### Java

- TLS: `SSLContext.getInstance("TLSv1.3")` or, better, the default context with
  `jdk.tls.disabledAlgorithms` tightened. Hybrid key exchange needs JDK 27 (JEP 527); before
  that, the JDK's own TLS has no post-quantum group, and the options are a newer JDK or
  terminating TLS in a proxy that has one.
- Keys and signatures: `KEM.getInstance("ML-KEM")` and `Signature.getInstance("ML-DSA")` from
  JDK 24, or Bouncy Castle 1.79 and later on older JDKs.
- Interim classical: `ECGenParameterSpec("secp384r1")`, RSA 3072 and up, `SHA384with...`.

### .NET

Protocol versions: leave `SslProtocols.None` (OS default) or set `Tls13` with `Tls12`; never
name `Tls` or `Tls11`. Key exchange groups come from the OS TLS stack. PQC primitives: see the
floor table.

### Rust

rustls with the aws-lc-rs provider offers X25519MLKEM768; enable the `prefer-post-quantum`
feature to put it first. With `native-tls` or `openssl` crates the linked library decides.

## 6. SSH

```
# general: hybrid first, classical fallback while old clients remain
KexAlgorithms mlkem768x25519-sha256,sntrup761x25519-sha512,sntrup761x25519-sha512@openssh.com,curve25519-sha256,ecdh-sha2-nistp384
# CNSA 1.0 interim where no PQ key exchange is available
# KexAlgorithms ecdh-sha2-nistp384
HostKeyAlgorithms rsa-sha2-512,ecdsa-sha2-nistp384
Ciphers aes256-gcm@openssh.com,aes256-ctr
MACs hmac-sha2-512-etm@openssh.com,hmac-sha2-512
```

- An algorithm name the installed OpenSSH does not know is a config error that can lock out
  remote access. Check with `ssh -Q kex` on the target version, validate with `sshd -t`, and
  keep an existing session open while reloading. This is why SSH daemon changes are tier B on
  hosts and tier A only in an image that CI builds and tests.
- Key exchange is the harvest-now-decrypt-later exposure and has a post-quantum answer today.
  Host and user keys are signatures: as of this writing OpenSSH has no post-quantum signature
  algorithm [VERIFY], so the interim is RSA 3072 and up with `rsa-sha2-512`, or
  `ecdsa-sha2-nistp384`. Ed25519 is flagged under CNSA; in the `general` profile, replacing
  working Ed25519 keys with RSA buys nothing against a quantum attacker and is not worth the
  churn. Say so plainly.
- Remove `ssh-rsa` (SHA-1), `ssh-dss`, `diffie-hellman-group1-sha1`, `group14-sha1`, CBC
  ciphers, `hmac-sha1`, `hmac-md5`.

## 7. IPsec and VPN

- Interim classical (CNSA 1.0 shape): AES-256-GCM, SHA-384 PRF, group 20 (P-384) or a 3072-bit
  and larger MODP group. strongSwan: `aes256gcm16-prfsha384-ecp384`.
- Remove groups 1, 2, 5, and 22 to 24 (the advisory names 22 to 24), 3DES, MD5, SHA-1.
- Post-quantum today, two standards-based routes: a post-quantum pre-shared key mixed into
  IKEv2 (RFC 8784), which needs no new algorithm support in principle but must be supported by
  both gateways; and additional key exchanges in IKEv2 (RFC 9370) carrying ML-KEM, which needs
  recent software on both ends (strongSwan 6 has it [VERIFY syntax and version for the build in
  use]).
- A site-to-site tunnel has a counterparty. Both sides change together: tier B at best, and a
  vendor question when the other end is a partner's appliance.
- WireGuard: add a per-peer `PresharedKey` (its documented post-quantum mitigation), delivered
  out of band and rotated. OpenVPN: `tls-version-min 1.3`, `tls-groups` with a hybrid when the
  linked OpenSSL is 3.5 or later, `data-ciphers AES-256-GCM`.
- Cloud VPN: narrow the accepted proposals in IaC (DH groups 20 or 21, AES-256-GCM, SHA-384);
  check the provider's documentation for post-quantum options [VERIFY].

## 8. Certificates and PKI

- New and renewed keys: P-384 or RSA 3072 and up, signed with SHA-384. The advisory: "Verify
  the use of RSA 3K or P-384 as the base size for roots", with 2K only where legacy support
  demands it.
- cert-manager: `privateKey: {algorithm: ECDSA, size: 384}` (or `RSA` with `size: 3072` or
  4096) and `rotationPolicy: Always` so renewal actually produces the new key.
- ACME clients: set the key type explicitly (for certbot, `--key-type ecdsa --elliptic-curve
  secp384r1`).
- Post-quantum certificates: OpenSSL 3.5 can generate ML-DSA keys and certificates
  (`openssl genpkey -algorithm ML-DSA-87`), which is useful for an internal PKI pilot and for
  testing that parsers, storage columns, and handshake buffers cope with keys and signatures
  several kilobytes long. Public CAs and browsers are on their own timeline [VERIFY current
  status before promising anything]; plan a pilot, not a cutover.
- Order of operations: new trust anchors distributed and trusted everywhere, then intermediates,
  then leaf certificates; old anchors removed last. Pins and bundled CA files in the repo are
  the things that break: find them first.
- A private key found in the repository is compromised whatever its algorithm. The fix is
  rotation and revocation by its owner (tier C); removing the file is cleanup, not remediation.

## 9. Code and artifact signing

- CNSA 2.0 puts software and firmware signing first in line, and allows LMS or XMSS
  (SP 800-208) for it in addition to ML-DSA-87. LMS and XMSS are stateful: reusing a one-time
  key breaks the scheme, so they belong in an HSM that manages state, never in a CI script
  with a key file.
- Interim: RSA 3072 and up or P-384 with SHA-384. Remove SHA-1 digests (`openssl dgst -sha1`,
  `/fd SHA1`) now.
- Tool support for post-quantum signatures (cosign and Sigstore, GnuPG, Authenticode, Apple
  code signing, package managers) varies and changes: check each tool's current release notes
  [VERIFY per tool]. Where the platform owner dictates the algorithm (Apple, Microsoft, app
  stores), it is a vendor item.
- Verifiers first: ship the new public key or trust root in a release signed with the old key,
  wait for it to reach the field, then switch the signer. For anything customers have already
  installed, this lead time is the schedule.

## 10. Tokens (JWT, JOSE, SAML)

- Short-lived tokens signed with RSA or ECDSA are not a harvest-now-decrypt-later exposure:
  forging them needs a quantum computer during the token's lifetime. Fix weak parameters (RSA
  under 3072, `none`, HS256 with a guessable secret), then put the algorithm behind
  configuration so it can change. Do not present this as urgent PQC work.
- Long-lived signed objects (licenses, offline credentials, signed documents and records) are
  different: the signature must hold for as long as someone relies on it. Those rank with code
  signing.
- Changing the signer does nothing for records that are already signed. Where old signatures
  must stay verifiable for years, plan for them separately: re-sign with the new algorithm
  while the old signature can still be trusted, or bind the records to a trusted time now (an
  RFC 3161 timestamp, or an evidence record per RFC 4998 that is renewed with stronger
  algorithms). Say which records, roughly how many, and who holds them. It is a tier C item.
- JWE and any token that encrypts with RSA-OAEP or ECDH-ES is key establishment: it has the
  confidentiality exposure. The same holds for data keys wrapped with RSA and stored or sent
  with the data: new code protects new data only, and what an adversary already copied stays
  exposed. Re-wrapping stored copies is its own work item.
- Interim: ES384 or PS384 with a 3072-bit key. Verifiers accept both old and new before
  issuers switch; publish both keys in the JWKS during overlap.
- Post-quantum JOSE and COSE algorithm identifiers were still being standardized when this was
  written [VERIFY]. Do not ship a draft identifier to third-party verifiers.

## 11. Crypto agility and key custody

How to judge these is in practice-areas.md; this is what to change.

- **One home for the algorithm.** When the same algorithm name is hardcoded in many files, the
  first work item is a single module or config key that states key type, size, signature
  algorithm, TLS floor, and group list, read everywhere else. It makes the eventual algorithm
  change a one-line diff with a test, and it makes the inventory accurate. Keep it boring: a
  constants module and an allow list. Do not build a pluggable crypto framework. Tier A when
  behavior does not change and tests cover it.
- **Fixed-size fields.** Widen in two steps: first the storage and every reader (an unbounded
  type, or tens of kilobytes), then the writers. Never edit a migration that has already run;
  add a new one. A migration that rewrites a large table can lock it, so name the database's
  online method in the work item. Tier B. A validator maximum or a buffer constant with tests
  is tier A.
- **Algorithm identifiers.** Add an `alg` or format-version field to new records, with the
  current algorithm as the value for existing rows. Verifiers select by that field against an
  allow list, never by whatever the message claims without one. Additive: tier A.
- **Pins.** Add the next key's pin beside the current one and ship it; the server changes only
  after the slowest client has it. If the pin is to a leaf key, moving it to an intermediate
  the team controls shortens every later change. Removing pinning to make a migration easier
  is the owner's decision, not a side effect. Tier B.
- **Boot and firmware trust.** Not changeable from the repo for devices already shipped: they
  go in the mitigation register with their field life. For the next hardware revision, ask
  for a second key slot or for LMS or XMSS verification (CNSA 2.0 names both for firmware) and
  check the bootloader's support for the exact version [VERIFY per bootloader].
- **Keys in the repo or in code.** Replace the literal with a lookup (environment, secret
  manager, KMS) in one change: tier B, because the deployment must supply the value first.
  Rotate the key: tier C. Both are required; a key that moved but was not rotated is still the
  committed one. When the change is saved as a patch for review, blank the value on the removed
  line: the patch would otherwise carry the secret into a second file and into whatever tracker
  it is attached to. For signing keys, prefer a KMS or HSM key the code asks to sign over a key
  file the code loads: the next algorithm is then a new key and a config change. Check that the
  service offers the key type you plan to move to; ML-DSA and ML-KEM key support differs by
  provider, region, and HSM firmware [VERIFY for the provider in use].
- **Hand-rolled cryptography.** Replace it with the library's authenticated construction.
  Where stored data was protected by the old code, plan read-old and write-new behind a
  version marker, then a backfill. Tier B; tier C where a key changes hands.

## 12. Observability: logging what is negotiated

The advisory's action 6 wants detection of weak cryptography in live traffic and proof that
changes work. A repo can supply the cheapest version of that: log the negotiated parameters at
the edge, then count.

- nginx: add `$ssl_protocol`, `$ssl_cipher`, and `$ssl_curve` to the `log_format`.
- HAProxy: `%sslv` and `%sslc` in the log format.
- Envoy: `%DOWNSTREAM_TLS_VERSION%` and `%DOWNSTREAM_TLS_CIPHER%` in the access log.
- AWS ALB: connection logs record the TLS protocol and cipher, and whether a classical or
  post-quantum key exchange was used.
- Application servers: the TLS connection state exposes version and cipher suite in every
  mainstream runtime; whether it exposes the group varies by version [VERIFY].
- Network sensors (someone else's deployment): Zeek writes `version`, `cipher`, and `curve` per
  connection in `ssl.log`, and `kex_alg` and `host_key_alg` in `ssh.log`. Those five fields
  answer "who still negotiates the old thing".

What to alert on: TLS below 1.2 at all; TLS 1.2 where 1.3 is expected; a classical group on an
endpoint that offers a hybrid (that is the population still exposed); SSH key exchange without
a post-quantum component; SHA-1 anywhere.

Adding log fields is tier A. It is also the evidence for removing a fallback later.

## 13. Compatibility risks to state in every plan

- **Bigger handshakes.** An X25519MLKEM768 client key share is 1216 bytes, so the ClientHello
  no longer fits one packet. Old middleboxes, some load balancers, and some embedded clients
  mishandle that. Roll out behind a flag or on one listener first, and watch handshake
  failure rates.
- **TLS 1.3 only cuts off old clients.** Know who they are from logs before removing 1.2.
- **Group mismatch costs a round trip.** A client that guesses the wrong key share gets a
  HelloRetryRequest. Usually harmless, measurable on latency-sensitive paths.
- **Post-quantum signatures and certificates are large.** ML-DSA signatures and keys run to
  kilobytes. Fixed-size database columns, header limits, QR codes, and constrained devices are
  where this bites.
- **FIPS mode and validated modules.** A FIPS-validated library build may not include the new
  algorithms yet, and may reject a hybrid whose classical half is not approved in that mode
  (one distribution's FIPS policy accepts SecP384r1MLKEM1024 but not X25519MLKEM768). If the
  system must run in FIPS mode, check the module's certificate and security policy first.
- **Pinned peers.** Anything that pins a certificate, key, or algorithm list breaks on change:
  mobile apps, partner integrations, IoT fleets. They set the schedule.
- **The other end of a tunnel or integration** is someone else's change window.
