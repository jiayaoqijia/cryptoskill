# Where to look by hand

The scanner matches patterns it knows. This file is the sweep for what patterns miss, organized
by the surfaces the advisory names. Spend the effort where the repo actually has that surface;
skip sections that do not apply. Record what you find in `triage.json` under `added`.

## First: what decides the answer when nothing is configured

Most services never set a TLS version or a key exchange group. The runtime's defaults decide,
so "no finding" in a file with a TLS listener means "defaults apply", and the default depends
on the version in `components.csv`.

| Stack | What decides | How to confirm |
|---|---|---|
| Go | The Go version that built the binary (`go` directive, toolchain, builder image) | `go version -m BINARY`; a set `CurvePreferences` overrides the default, including turning the hybrid off |
| Node.js | The OpenSSL bundled in that Node build | `node -p process.versions.openssl` |
| Python | The OpenSSL the interpreter links | `python -c "import ssl; print(ssl.OPENSSL_VERSION)"` |
| Java | The JDK version and `java.security` (`jdk.tls.disabledAlgorithms`, `jdk.tls.namedGroups`) | `java -version`, then the security file of that JDK |
| nginx, HAProxy, Apache, Envoy | The TLS library the binary was built against, which comes from the base image | `nginx -V`, `haproxy -vv`, `httpd -V`, or the image's package list |
| .NET | The OS: SChannel on Windows, OpenSSL on Linux | OS and OpenSSL version of the host or image |
| Managed edges (CDN, cloud load balancer, API gateway) | The provider's TLS policy | IaC policy name, then the provider's current documentation for what that policy contains |

A base image tag such as `debian:bullseye` pins an OpenSSL generation. A floating tag
(`latest`, `stable`, no tag) means the answer changes without a commit: note it.

## TLS

- Every listener and every outbound client, not only the public edge: service-to-service
  calls, database drivers, message brokers, caches, SMTP, LDAP, gRPC channels, webhooks.
- Framework config that hides TLS settings: Spring `server.ssl.*`, Kestrel options, ASP.NET
  `appsettings`, Rails `force_ssl`, Django `SECURE_*`, Helm values, Envoy and Istio
  `DestinationRule` and `PeerAuthentication`, service mesh mTLS modes.
- Ingress controller ConfigMaps and annotations, API gateway stage settings, CDN behaviors.
- Connection strings: `sslmode`, `ssl=true`, `encrypt`, `tls=true`, and URL schemes
  (`redis://` against `rediss://`, `amqp://` against `amqps://`, `http://` to another service).
  A cleartext link is outside the advisory's algorithm lists, but there is nothing to migrate
  until it is encrypted, so report it.
- Certificate pinning and custom trust stores: pins and bundled CA files are the "references to
  old certificate chains or trust anchors" the advisory wants removed, and they are what breaks
  when a certificate is reissued with a new algorithm.
- Mutual TLS: the client certificates are credentials (action 4), often issued by a small
  internal CA nobody lists.

## SSH

- `sshd_config` and `ssh_config` in images, Ansible roles, cloud-init, Packer templates.
- Keys provisioned by IaC (`aws_key_pair`, `tls_private_key` in Terraform, which also writes
  the private key into state), deploy keys in CI settings, `authorized_keys` baked into images.
- Library clients with their own algorithm lists: paramiko, x/crypto/ssh, JSch, sshj, libssh2.
  Old JSch and paramiko versions cap what can be negotiated regardless of the server.
- Git over SSH to a host the team does not run: the host's key exchange is the vendor's.

## IPsec, VPN, and other tunnels

- strongSwan, Libreswan, cloud VPN resources, SD-WAN templates, WireGuard, OpenVPN, Tailscale
  or ZeroTier ACL files (those are vendor products: list them as components).
- Proposals inherited from defaults when none are set. Cloud VPNs accept a wide default set
  unless the IaC narrows it.
- Pre-shared keys in IKEv2 (RFC 8784) and WireGuard's `PresharedKey` are documented
  post-quantum mitigations: record whether they are in use.

## PKI and certificates

- Issuers: cert-manager `Issuer` and `ClusterIssuer`, Vault PKI roles (`key_type`, `key_bits`),
  step-ca, cfssl, ACM Private CA, AD CS templates, ACME client flags.
- What the repo requests against what gets issued: an ACME client that does not set a key type
  gets the client's default.
- Lifetimes: a root or intermediate valid past the point its algorithm is trusted is a trust
  anchor problem (action 3). Read `not_after` on every CA certificate found.
- Keystores (`.p12`, `.jks`) are opaque to the scanner. List them, and ask for
  `keytool -list -v` output from someone who has the password. Do not ask for the password.

## Code, artifact, and firmware signing

- CI workflows and release scripts: `cosign`, `gpg`, `signtool`, `codesign`, `jarsigner`,
  `apksigner`, `notation`, package signing (rpm, deb, npm provenance, Maven Central PGP),
  container image signing policy, SBOM attestation.
- Update channels: auto-updaters (Sparkle, Squirrel, electron-updater, TUF, OTA frameworks)
  embed a verification key in shipped software. That key is a trust anchor in customers'
  hands, the slowest thing in the system to rotate, and the advisory's reason for "install
  necessary software ... to ensure that systems recognize future updates signed with the new
  certificates".
- Secure boot and firmware: signing keys in a build pipeline, `sbsign`, vendor SDK signing
  tools. Hardware roots of trust cannot be changed in the field: these go to the mitigation
  register with a hardware refresh path.
- The algorithm is in the key or certificate, not the command. Where the key lives in a KMS or
  HSM, the IaC key spec (`customer_master_key_spec`, `key_spec`, `algorithm`) says what it is.

## Tokens and identity credentials

- JWT and JOSE: the signing algorithm, the key source (JWKS URL, KMS, file), and the list of
  algorithms a verifier accepts. Token lifetime sets the exposure: minutes for an access token,
  years for a signed license or an offline credential.
- SAML metadata (signature and digest method URIs), OIDC discovery documents, mTLS client
  certificates, SPIFFE/SPIRE trust domains, WebAuthn and passkey attestation settings, API
  request signing schemes (SigV4-style HMAC is symmetric).
- An identity provider the team does not run decides its own algorithms: list it as a vendor
  component with the algorithms it presents.

## Application-level and data-in-transit crypto

- Envelope encryption and key wrapping with RSA or ECDH (KMS data keys, JWE, PGP, age, HPKE,
  sealed boxes, Signal-style ratchets). Wrapped keys travel and are stored with the data, so
  this is harvest-now-decrypt-later exposure even with no TLS in the picture.
- End-to-end or field-level encryption between clients and servers, encrypted backups shipped
  off-site, file transfer encryption (PGP-encrypted SFTP drops are common in finance and
  logistics).
- Blockchain and wallet code (secp256k1, Ed25519) is quantum-vulnerable by design and cannot be
  reconfigured: list it, and do not propose swapping its curve.

## Wi-Fi and device links

Only where the repo provisions networks or devices: `hostapd`, `wpa_supplicant`, MDM profiles,
IoT provisioning (BLE pairing, Zigbee, LoRaWAN keys, DTLS with PSK or raw public keys). For
fleets of constrained devices, the algorithm is often fixed in silicon: mitigation register.

## Key custody, homemade code, and agility

The scanner's `practice_areas` block starts this; practice-areas.md says how to judge it.
By hand:

- Custody: Dockerfiles that `COPY` a key or certificate into an image, compose and Kubernetes
  volume mounts that deliver one, CI secrets used by signing steps, IaC that creates KMS keys
  (the key spec is the algorithm), and README or runbook lines that say where keys are kept.
- Homemade code: directories named `crypto`, `security`, `utils`, or `legacy`; anything
  described as obfuscation, scrambling, or "lightweight encryption"; custom token formats.
- Agility: the tables, structs, and message formats that hold signatures, public keys, wrapped
  keys, and tokens (is there an algorithm or version field?); API schemas and validators with
  exact lengths; header, cookie, QR, and radio payload limits; mobile and device clients that
  pin; bootloader and firmware signing configuration and what the hardware fixes for life.

## Components nobody thinks of as crypto

- Vendored and third-party code (the scanner lists skipped vendor directories and does not
  read them). A vendored TLS stack or SSH library is a product with a patch level.
- Sidecars, service mesh proxies, database proxies, secrets managers, HSM clients.
- SaaS in the data path: CDN, WAF, email relay, payment processor, identity provider, log
  shipper. They terminate or originate TLS for the product. Each is a line in the vendor list.
- Build and deploy tooling that holds trust: package registries, artifact stores, CI runners.

## Reading the result honestly

Finish the sweep by writing down, for the report's "Not visible from this repository" section:
which surfaces exist but are configured elsewhere, which components are opaque, and which
questions only a person can answer (data lifetimes, owners, what is actually deployed). A short
list of precise questions is worth more to the reader than a guess.
