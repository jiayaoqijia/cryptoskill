# Node.js / JavaScript / TypeScript (and browsers)

Check: `node -p "process.versions.node + ' openssl ' + process.versions.openssl"`. Node bundles its own OpenSSL unless built with `--shared-openssl` (distro packages, some Docker images); then the system OpenSSL decides.

| Feature | Version |
|---|---|
| TLS hybrid `X25519MLKEM768` by default | Node versions bundling OpenSSL 3.5+ (Node 24 line onward; confirm `process.versions.openssl`) |
| WebCrypto / `crypto` ML-KEM-512/768/1024 | Node 24.7+ (needs OpenSSL 3.5+) |
| WebCrypto ML-DSA-44/65/87 | recent Node 24.x+ (check the `webcrypto` docs for your version) |
| WebCrypto hybrid KEMs (e.g. `MLKEM768-X25519`, `MLKEM1024-P384`) | Node 26.10+ / 24.22+ |
| Runtime capability check | `crypto.subtle.supports(...)` (check availability in your version) |

The Node WebCrypto module is marked "active development"; pin the Node version (`engines`, `.nvmrc`, Docker tag) when relying on PQ APIs.

## TLS

`https`, `tls`, `fetch` (undici), `axios`, `got`, DB drivers: all use Node's `tls` defaults unless options override them. Search for `ecdhCurve`, `ciphers`, `minVersion`, `secureOptions`, `--tls-*` flags, `NODE_OPTIONS`.

```js
// Prefer: no ecdhCurve option at all (OpenSSL default list, PQ first).
// If a list is required:
https.createServer({ key, cert, minVersion: 'TLSv1.2', ecdhCurve: 'X25519MLKEM768:X25519:P-256:P-384' }, app);
```

`tls.DEFAULT_ECDH_CURVE` is `'auto'` by default; if code sets it to a classical curve, remove that. Verify with `scripts/check_tls.sh`.

## ML-KEM / ML-DSA

Use `crypto.subtle` (WebCrypto) or `node:crypto` key generation per your Node version's docs. Algorithm names follow WebCrypto (`'ML-KEM-768'`, `'ML-DSA-65'`, hybrid `'MLKEM768-X25519'`); key formats include `spki`, `pkcs8`, `jwk`, `raw-public`, `raw-seed`. Look up the exact encapsulate/decapsulate and sign/verify method names in the docs for the installed version (the API is new and has changed between releases); write a round-trip test that pins the behavior.

Feature-detect and fail loudly rather than silently falling back:

```js
async function assertPQ() {
  try {
    await crypto.subtle.generateKey({ name: 'ML-DSA-65' }, false, ['sign', 'verify']);
  } catch (e) {
    throw new Error(`ML-DSA-65 unavailable in Node ${process.versions.node} / OpenSSL ${process.versions.openssl}`);
  }
}
```

**Browsers:** WebCrypto PQ algorithms are not broadly available in browsers yet. Browser → server TLS is already hybrid PQ in current Chrome, Edge, Firefox and Safari releases if your server supports it. For browser-side app crypto, keep the agile envelope and `TODO(pqc)`; don't ship a JS/WASM PQ library to production without an audit trail.

Avoid in production: `crystals-kyber`, `pqc-kyber`, random npm "kyber"/"dilithium" packages, `@noble/post-quantum` only after your own review (it is well-regarded and audited in parts, but check its audit status for the algorithms you use and pin versions).

## Symmetric, hashes, randomness

`crypto.createCipheriv('aes-256-gcm', key32, iv12)` + `getAuthTag()` / `setAuthTag()`, or `chacha20-poly1305`. `crypto.createHash('sha384')`. `crypto.randomBytes`, `crypto.randomUUID`, `crypto.getRandomValues`; never `Math.random()` for security. Passwords: `argon2` (node-argon2) or `crypto.scrypt`. Remove `crypto-js` AES (CBC with MD5-based KDF from passphrases), `md5`, `sha1` packages from security uses, `node-rsa`, `elliptic` (has had signature-malleability CVEs; prefer native), `node-forge` for new crypto.

## JWT

`jsonwebtoken`, `jose` (panva), `fast-jwt`: check ML-DSA (`ML-DSA-65`, RFC 9964) support in the installed version. `jose` tends to add new JOSE algorithms early when the runtime supports them. Otherwise `kid` agility + `TODO(pqc)`. Watch header/cookie sizes (`tokens-certs-signing.md`).

## Grep hints

`publicEncrypt`, `privateDecrypt`, `generateKeyPair('rsa'`, `'ec'`, `'ed25519'`, `'x25519'`, `createECDH`, `diffieHellman`, `createDiffieHellman`, `createSign('RSA-SHA256')`, `{ name: 'RSA-OAEP' }`, `{ name: 'ECDH' }`, `{ name: 'ECDSA' }`, `algorithm: 'RS256'`, `ecdhCurve`, `tweetnacl` `box`, `libsodium-wrappers` `crypto_box_seal`.
