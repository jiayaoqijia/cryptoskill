# Launch copy

Verify before posting: every standard cited here was checked on 2026-12-03 against
rfc-editor.org and csrc.nist.gov (RFC 10024, RFC 9964, NIST IR 8547 final of 2026-10-27).

## X / Twitter (thread)

1/ Your crypto needs a beard. Meet harden 🛡️: post-quantum readiness for any repo.

npx skills add ashayas/harden

Then tell your agent "Use harden to scan this repo." You get a crypto inventory (CycloneDX CBOM), a gap list, and per-site fixes. Works in Claude Code, Codex and Cursor.

Read-only scan; fixes are dry-run and branch-only.

2/ The surprise: most repos have very little to change in code.

Hybrid PQ TLS (X25519MLKEM768) is already the default in OpenSSL 3.5, Go 1.24, rustls, Node 22.20+, and OpenSSH 10.

The usual fix is deleting an old curve pin.

3/ PQ key exchange doesn't make handshakes slower. We measured: ML-KEM-768 is as fast as X25519.

The cost is bytes, about +1.1 KB each way. Signatures are the heavy part: ML-DSA is 2.4–4.6 KB.

So the skill picks per site instead of doing a blanket swap.

4/ Each finding is classified:
• fix now (auto, on a branch)
• needs sign-off (stored data, keys, runtimes)
• blocked by the ecosystem (public certs, WebRTC, JWT libraries)
• classical weaknesses (MD5 passwords, 3DES, disabled cert checks)

5/ harden needs only Python and git, and never prints secrets.

Apply only runs on a new branch, never commits or pushes, and every change keeps classical peers working.

NIST deprecates RSA/ECC after 2030. Start with the inventory.

## LinkedIn

**How much post-quantum work is actually in your codebase?**

Install: `npx skills add ashayas/harden`
Then tell your agent: "Use harden to scan this repo." (To fix: "Use harden to apply the safe fixes on a new branch.")
The scan is read-only; apply is dry-run by default and only works on a new branch.

I wanted a straight answer to that, so I built harden, an open-source agent skill for post-quantum readiness. (Yes, the logo is a shield with a beard. It hardens things.) It works with Claude Code, OpenAI Codex, Cursor, and other agents that support the Agent Skills format. Pointed at a repo, it:

1. Inventories every cryptography use into a standard CycloneDX CBOM.
2. Lists the quantum-readiness gaps, sorted into fix now, needs sign-off, blocked by the ecosystem, and classical weaknesses.
3. Applies the smallest safe fix for each site, on a branch, with your tests run afterwards.

What I learned building it:

- For most application repos, the answer is "less than you'd think". Hybrid post-quantum TLS key exchange (X25519MLKEM768, standardized as RFC 10024) is already the default in current OpenSSL, Go, rustls, Node.js and OpenSSH. The typical fix is to remove an old curve pin or upgrade a runtime.
- Post-quantum key exchange isn't a latency problem. ML-KEM-768 is as fast as X25519 in our benchmarks; it costs about 1 KB more on the wire each way. Signatures are where the real cost is (ML-DSA: 2.4–4.6 KB), and that's also where the ecosystem isn't ready yet: public certificates, browsers' WebRTC, most JWT libraries.
- AES-128, SHA-256 and your password hashing don't need a "quantum upgrade".
- NIST's final IR 8547 (October 2026) deprecates RSA and ECC after 2030, so the inventory is worth doing now, even where the fixes have to wait.

It's MIT-licensed, needs only Python and git, and never prints secrets.

github.com/ashayas/harden
