# 05 — Servers and infrastructure rules (CIS Benchmarks, NIST)

> Open this file when the intake includes **any hosting**: VPS or bare metal, Docker, Kubernetes, AWS, GCP, Azure, serverless, Cloudflare or another CDN, or reverse proxies (Nginx, Caddy, Traefik, HAProxy, Apache).
> Ready-to-use hybrid PQ TLS and SSH configs are in `07-pqc.md` §PQC-TLS / §PQC-SSH / §PQC-SRV.

---

## SRV-OS — Operating system hardening

#### SRV-OS-01 · MUST
**Rule:** Harden hosts against the matching **CIS Benchmark** (Level 1 at minimum; Level 2 for sensitive systems), or use a CIS-hardened image. Record the deviations.
**Why:** It is a vetted, auditable baseline.
**Verify:** OpenSCAP (`oscap xccdf eval --profile cis ...`), CIS-CAT, or Lynis report; score and deviations recorded.
**Ref:** CIS Benchmarks (Ubuntu, Debian, RHEL, Amazon Linux, Windows Server); NIST SP 800-123

#### SRV-OS-02 · MUST
**Rule:** Install the minimum: remove unused packages, services, compilers (on prod), and listening daemons.
**Why:** Less code means less attack surface.
**Verify:** `ss -tulpn` shows only the expected listeners; `systemctl list-unit-files --state=enabled` has been reviewed.
**Ref:** CIS Benchmarks §2; CIS Controls v8 4.8

#### SRV-OS-03 · MUST
**Rule:** Apply security updates automatically (`unattended-upgrades`, `dnf-automatic`, or the managed-OS patching service), with reboot orchestration for kernel updates and livepatch where available.
**Why:** Unpatched hosts are the easiest entry point.
**Verify:** The config file, plus the last patch date per host.
**Ref:** CIS Controls v8 7.3; PCI DSS 4.0 Req 6.3.3

#### SRV-OS-04 · MUST
**Rule:** Enable host audit logging (`auditd` with a CIS rule set, journald persistence) and forward it to central logging (XC-LOG-04).
**Why:** You need forensics and detection on the host.
**Verify:** `auditctl -l` shows the rules; logs arrive in the SIEM.
**Ref:** CIS Benchmarks §4 (Logging and Auditing); NIST SP 800-92

#### SRV-OS-05 · MUST
**Rule:** Lock down file permissions and kernel settings: no world-writable files in system paths, `/tmp` mounted `noexec,nosuid,nodev` where compatible, and sysctl hardening (`kernel.kptr_restrict=2`, `kernel.dmesg_restrict=1`, `net.ipv4.conf.all.rp_filter=1`, `fs.protected_symlinks=1`, `net.ipv4.conf.all.accept_redirects=0`, `net.ipv4.tcp_syncookies=1`), plus ICMP echo rate limiting at the host firewall.
**Why:** It limits privilege escalation and network attacks.
**Verify:** `sysctl -a | grep -E 'kptr|dmesg|rp_filter|protected_|tcp_syncookies'`; `findmnt /tmp`.
**Ref:** CIS Benchmarks §1, §3

#### SRV-OS-06 · SHOULD
**Rule:** Enable a mandatory access control system (AppArmor or SELinux in enforcing mode) and host intrusion or file-integrity monitoring (AIDE, Wazuh, Falco, or a cloud equivalent).
**Why:** It contains compromised processes and detects tampering.
**Verify:** `getenforce` shows `Enforcing`, or `aa-status` shows profiles enforced; FIM alerts are tested.
**Ref:** CIS Benchmarks §1.6; CIS Controls v8 13.x

---

## SRV-SSH — SSH

#### SRV-SSH-01 · MUST
**Rule:** Allow key-only authentication: `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitEmptyPasswords no`, `PubkeyAuthentication yes`.
**Why:** It removes password brute force.
**Verify:** `sshd -T | grep -Ei 'passwordauthentication|kbdinteractive|permitempty'`.
**Ref:** CIS Benchmarks §5.2 (SSH Server); CWE-307

#### SRV-SSH-02 · MUST
**Rule:** Set `PermitRootLogin no`. Admins log in as named users and escalate with `sudo` (logged).
**Why:** It gives accountability and removes the most-targeted account.
**Verify:** `sshd -T | grep permitrootlogin` shows `no`.
**Ref:** CIS Benchmarks §5.2

#### SRV-SSH-03 · MUST
**Rule:** Prefer **hybrid post-quantum key exchange**: `mlkem768x25519-sha256` (OpenSSH ≥ 9.9; the default since 10.0) first, then `sntrup761x25519-sha512` (OpenSSH ≥ 9.0), then `curve25519-sha256` for old clients. Remove finite-field `diffie-hellman-group*` (OpenSSH 10.0 already removes them from sshd's defaults). See PQC-SSH-01 for the exact config.
**Why:** SSH sessions can be recorded now and decrypted later.
**Verify:** `ssh -v user@host 2>&1 | grep "kex: algorithm"` shows `mlkem768x25519-sha256`; `sshd -T | grep kexalgorithms`.
**Ref:** OpenSSH 10.0 release notes; openssh.com/pq.html; CIS Benchmarks §5.2

#### SRV-SSH-04 · MUST
**Rule:** Allow only modern algorithms: host and user keys Ed25519 (or ECDSA P-256/384, or RSA ≥ 3072 with `rsa-sha2-*` signatures); ciphers `chacha20-poly1305@openssh.com,aes256-gcm@openssh.com,aes128-gcm@openssh.com`; MACs `*-etm@openssh.com` only. No DSA, no `ssh-rsa` (SHA-1), no CBC.
**Why:** It removes broken or legacy primitives.
**Verify:** `ssh-audit <host>` shows no fail or warn items (except documented compatibility ones).
**Ref:** CIS Benchmarks §5.2; NIST SP 800-131A Rev2

#### SRV-SSH-05 · MUST
**Rule:** Restrict who can SSH (`AllowGroups`/`AllowUsers`), expose SSH only through a bastion or VPN or zero-trust access (AWS SSM Session Manager, GCP IAP, Azure Bastion, Cloudflare Access, Tailscale), and prefer short-lived SSH certificates (`TrustedUserCAKeys`) or MFA. Set `MaxAuthTries 3`, `LoginGraceTime 30`, `ClientAliveInterval 300`, `AllowAgentForwarding no`, `X11Forwarding no`.
**Why:** It reduces exposure and the lifetime of credentials.
**Verify:** SSH (port 22) isn't reachable from the internet (`nmap` from outside); the `sshd -T` output has been reviewed.
**Ref:** CIS Benchmarks §5.2; CIS Controls v8 12.7

#### SRV-SSH-06 · SHOULD
**Rule:** Add brute-force mitigation for any SSH that is exposed (fail2ban or sshguard, or `PerSourcePenalties` in OpenSSH ≥ 9.8) and alert on unusual logins.
**Why:** It slows attackers and detects them.
**Verify:** Fail2ban jail status, or the `PerSourcePenalties` setting in `sshd -T`.
**Ref:** CIS Controls v8 13.x; CWE-307

---

## SRV-DNS — DNS and domains

#### SRV-DNS-01 · MUST · custom domain
**Rule:** Protect the domain at the registrar: registrar lock (client transfer, update, and delete prohibited), registry lock for business-critical domains where offered, auto-renew with a valid payment method, registrar and DNS accounts under MFA (XC-ACCT-01), and a recovery email address that isn't on the same domain.
**Why:** Domain hijacking or expiry redirects all traffic and email, and lets attackers obtain valid TLS certificates.
**Verify:** `whois <domain>` shows `clientTransferProhibited` (plus update and delete prohibited where supported); auto-renew is on in the registrar console; the expiry date is at least a year away.
**Ref:** ICANN SSAC SAC044; NIST SP 800-81-2; CIS Controls v8 12.1

#### SRV-DNS-02 · SHOULD · custom domain
**Rule:** Sign zones with DNSSEC (DS record published at the registrar) where the DNS provider supports it, and monitor signature validity.
**Why:** It prevents spoofing and cache poisoning of your DNS answers.
**Verify:** `dig +dnssec <domain> A` returns RRSIG records; `delv <domain>` reports "fully validated"; DNSViz shows no errors.
**Ref:** RFC 4033; RFC 4034; RFC 4035; NIST SP 800-81-2

#### SRV-DNS-03 · MUST · custom domain
**Rule:** Remove dangling DNS records: CNAME, A, or AAAA records that point to deleted cloud resources, de-provisioned PaaS apps, storage buckets, CDN endpoints, or released IP addresses. Delete the DNS record before (or together with) the resource it points to, and scan the zone regularly.
**Why:** Dangling records allow subdomain takeover: an attacker claims the abandoned resource and serves content, gets certificates, and receives cookies on your subdomain.
**Verify:** Zone export reviewed: every record resolves to a resource you own; a takeover scanner (for example dnsReaper or subjack) reports nothing.
**Ref:** CWE-350; OWASP WSTG-CONF-10 (Test for Subdomain Takeover)

#### SRV-DNS-04 · MUST · custom domain
**Rule:** Configure email authentication for every domain: SPF listing only real senders and ending in `-all`; DKIM signing for every sending service; DMARC with `p=quarantine` or `p=reject` and aggregate reporting (`rua`). Domains that never send mail publish `v=spf1 -all` and `v=DMARC1; p=reject`. SHOULD also add MTA-STS and TLS-RPT for inbound mail.
**Why:** It stops spoofed email from your domain (phishing of users and staff, password-reset fraud).
**Verify:** `dig +short TXT <domain>`, `dig +short TXT _dmarc.<domain>`, and `dig +short TXT <selector>._domainkey.<domain>` show the records; a test message shows `spf=pass dkim=pass dmarc=pass` in its headers.
**Ref:** RFC 7208 (SPF); RFC 6376 (DKIM); RFC 7489 (DMARC); RFC 8461 (MTA-STS); CISA BOD 18-01

#### SRV-DNS-05 · MUST · CDN/WAF in front
**Rule:** When a CDN or WAF proxies the site, keep the origin address secret: no DNS records (including legacy, `direct`, `origin`, `ftp`, mail/MX, or old API hostnames) point to the origin IP; outbound email isn't sent from the origin host; and after enabling the proxy, move the origin to a new IP, because old IPs stay in historical DNS datasets. Then lock the origin to the proxy (SRV-WAF-02).
**Why:** A leaked origin IP lets attackers bypass the WAF, DDoS protection, and edge rate limits.
**Verify:** Zone review finds no record exposing the origin; searching the origin IP in passive-DNS and certificate-transparency tools finds nothing current; a direct request to the origin IP from outside is refused (SRV-WAF-02).
**Ref:** OWASP WSTG-INFO-02; CIS Controls v8 12.x, 13.x

---

## SRV-FW — Network and firewall

#### SRV-FW-01 · MUST
**Rule:** Deny inbound by default (nftables/ufw/firewalld, cloud security groups, or NSGs). Expose only 443 (and 80 for redirect or ACME) publicly. Everything else is private.
**Why:** It minimizes reachable attack surface.
**Verify:** `nmap -Pn -p- <public-ip>` from outside shows only 80 and 443; security group rules reviewed (no `0.0.0.0/0` except 80/443).
**Ref:** CIS Controls v8 4.4, 4.5; CIS cloud benchmarks (security groups)

#### SRV-FW-02 · SHOULD
**Rule:** Filter egress: application hosts and pods reach only the destinations they need (package mirrors, APIs, DB). Use an egress proxy or NAT with an allowlist for sensitive workloads.
**Why:** It blocks data exfiltration, C2 callbacks, and SSRF pivots.
**Verify:** From an app host, `curl https://example.org` fails unless example.org is allowlisted.
**Ref:** CIS Controls v8 13.x; NIST SP 800-41

#### SRV-FW-03 · MUST
**Rule:** Keep admin interfaces (DB consoles, dashboards, Kubernetes API, CI runners, monitoring UIs, `/admin`) off the public internet. Use VPN or zero-trust access with SSO and MFA.
**Why:** Exposed admin panels are prime targets.
**Verify:** External scan; the access-path documentation.
**Ref:** CIS Controls v8 12.x; OWASP API Top 10 2023 API8

#### SRV-FW-04 · MUST · cloud VPC
**Rule:** Segment the network into tiers: a public subnet holding only load balancers, proxies, or bastions; private subnets for application and worker hosts; and an isolated data subnet with **no route to the internet** that accepts database traffic only from the application tier. Add subnet-level network ACLs (stateless) with explicit deny and correct ephemeral-port return rules as a second filter beside security groups.
**Why:** Tiering limits what a compromised host can reach, and keeps data stores off the internet even if a security group is misconfigured.
**Verify:** Route tables: the data subnet has no internet or NAT gateway route (unless a documented need); the network ACL listing shows explicit allows and a final deny; a connection test from the public tier to the DB port fails.
**Ref:** CIS AWS/GCP/Azure Foundations Benchmarks (networking); NIST SP 800-53 SC-7; NIST SP 800-41

#### SRV-FW-05 · MUST · cloud VPC
**Rule:** Don't use the cloud provider's default security group, default firewall rules, or default VPC for workloads. Restrict the default security group to deny all inbound and outbound traffic, and allow no rule with `0.0.0.0/0` or `::/0` on administration or database ports.
**Why:** Default groups are often permissive and get attached to new resources silently.
**Verify:** AWS: `aws ec2 describe-security-groups --filters Name=group-name,Values=default` shows no rules; GCP: no `default-allow-*` firewall rules; Azure: no NSG rule with source `Any` on admin ports; CSPM findings are clean.
**Ref:** CIS AWS Foundations Benchmark (default security group restricts all traffic); CIS GCP Foundations Benchmark (default network)

#### SRV-FW-06 · MUST · hosts you operate
**Rule:** Host firewall rules (ufw, firewalld, nftables, iptables) are default deny inbound, persist across reboot, and cover **IPv6** with the same policy as IPv4 (ufw `IPV6=yes`, nftables `inet` family tables, or explicit `ip6tables` rules). Rate-limit SSH at the firewall (for example `ufw limit 22/tcp`) wherever SSH is exposed.
**Why:** Rules that vanish after a reboot, or an unfiltered IPv6 stack, silently bypass the firewall.
**Verify:** After a reboot, `ufw status verbose` or `nft list ruleset` shows the rules; `ip6tables -S` or the `inet` table covers IPv6; an external IPv6 scan (`nmap -6 -Pn <host>`) shows only intended ports.
**Ref:** CIS Benchmarks (host-based firewall, IPv4 and IPv6 sections); NIST SP 800-41

---

## SRV-TLS — TLS configuration

#### SRV-TLS-01 · MUST
**Rule:** Allow TLS 1.3 (preferred) and TLS 1.2 only. Disable SSLv3, TLS 1.0, and TLS 1.1 everywhere: edge, internal services, DB, mail, and admin interfaces.
**Why:** Older protocol versions have known attacks and are deprecated (RFC 8996).
**Verify:** `testssl.sh --protocols <host>:443` shows only TLS 1.2 and 1.3.
**Ref:** RFC 8996; NIST SP 800-52 Rev2; PCI DSS 4.0 Req 4.2.1; CIS Benchmarks (web servers)

#### SRV-TLS-02 · MUST
**Rule:** TLS 1.2 cipher suites are ECDHE with AEAD only (`ECDHE-ECDSA-AES256-GCM-SHA384`, `ECDHE-RSA-AES256-GCM-SHA384`, `ECDHE-ECDSA-CHACHA20-POLY1305`, `ECDHE-RSA-CHACHA20-POLY1305`, `ECDHE-*-AES128-GCM-SHA256`). No RSA key exchange, CBC, 3DES, RC4, NULL, EXPORT, or anonymous suites. TLS 1.3 suites stay at their defaults.
**Why:** It gives forward secrecy and AEAD, and removes known weak suites.
**Verify:** `testssl.sh -E -f <host>` shows no weak ciphers; Mozilla "Intermediate" or stricter.
**Ref:** NIST SP 800-52 Rev2; Mozilla Server Side TLS; CWE-327

#### SRV-TLS-03 · MUST
**Rule:** Send HSTS: `Strict-Transport-Security: max-age=63072000; includeSubDomains`. Add `preload` and submit to hstspreload.org only once every current and future subdomain is HTTPS-only and the domain is final (preloading is hard to undo; see XC-SDLC-06).
**Why:** It prevents SSL stripping and first-visit downgrade.
**Verify:** `curl -sI https://<host> | grep -i strict-transport`; the preload status on hstspreload.org.
**Ref:** RFC 6797; ASVS 5.0 V12 (Secure Communication)

#### SRV-TLS-04 · SHOULD
**Rule:** Revocation: enable **OCSP stapling** (`ssl_stapling on; ssl_stapling_verify on;`) **only where your CA still runs OCSP responders**. Many public CAs are phasing out OCSP in favor of CRLs and short-lived certificates (for example, Let's Encrypt ended OCSP in 2025). In that case, rely on short-lived certificates (≤ 90 days, automated) and CRLs. Verify your CA's current policy at run time.
**Why:** Revocation must work without leaking user browsing to the CA.
**Verify:** `openssl s_client -connect <host>:443 -status </dev/null | grep -A3 "OCSP response"` (if OCSP is used); the certificate lifetime and automation.
**Ref:** RFC 6960; RFC 6066 §8; CA/Browser Forum Baseline Requirements

#### SRV-TLS-05 · MUST
**Rule:** Automate certificates (ACME via certbot, Caddy, cert-manager, or cloud-managed certs) and monitor expiry (alert ≥ 14 days before), with Certificate Transparency monitoring for your domains and CAA DNS records that restrict issuing CAs.
**Why:** Expired certificates cause outages, and mis-issued certificates enable MITM.
**Verify:** `dig CAA <domain>`; the expiry-monitor alert config; a CT monitor (crt.sh alerts or a vendor) is configured.
**Ref:** RFC 8555; RFC 8659 (CAA); ASVS 5.0 V12

#### SRV-TLS-06 · MUST
**Rule:** Certificate keys are ECDSA P-256/P-384 or RSA ≥ 2048 (3072 preferred for long-lived certificates). Private keys are readable only by the TLS process (0600), or held in a KMS/HSM. Note: WebPKI certificates are still classical. PQ (ML-DSA) certificates are not broadly trusted by browsers yet (see PQC-PKI-01).
**Why:** Strong keys, protected key material, and a realistic PQ status.
**Verify:** `openssl x509 -in cert.pem -noout -text | grep "Public-Key"`; file permissions.
**Ref:** NIST SP 800-57; NIST SP 800-52 Rev2

#### SRV-TLS-07 · MUST
**Rule:** Enable **hybrid post-quantum key exchange** (`X25519MLKEM768`) at every TLS terminator that supports it (CDN, load balancer, reverse proxy, app server), keeping classical groups as a fallback. The config per product is in PQC-TLS-01 and §PQC-SRV.
**Why:** Harvest-now-decrypt-later applies to all recorded TLS traffic.
**Verify:** `openssl s_client -connect <host>:443 -groups X25519MLKEM768 -brief </dev/null` (OpenSSL ≥ 3.5) shows `Negotiated TLS1.3 group: X25519MLKEM768`.
**Ref:** draft-ietf-tls-ecdhe-mlkem; NIST IR 8547; see 07-pqc.md

#### SRV-TLS-08 · MUST
**Rule:** Redirect HTTP to HTTPS with 301/308 on every host. Don't serve content over HTTP (except the ACME challenge path).
**Why:** It ensures every user lands on TLS.
**Verify:** `curl -sI http://<host>/` returns a 301 or 308 to `https://`.
**Ref:** ASVS 5.0 V12; CWE-319

#### SRV-TLS-09 · MUST
**Rule:** Disable TLS compression and insecure renegotiation. Rotate session-ticket keys (or disable tickets if they can't be rotated). Enable TLS 1.3 0-RTT only for idempotent, replay-safe requests (off by default).
**Why:** It closes CRIME-type, renegotiation, forward-secrecy, and replay issues.
**Verify:** `testssl.sh -U <host>` (vulnerabilities) is clean.
**Ref:** RFC 8446 §8; RFC 7457; NIST SP 800-52 Rev2

#### SRV-TLS-10 · MUST
**Rule:** Internal service-to-service traffic is encrypted too: mTLS through a service mesh (Istio/Linkerd), or TLS with certificate verification. Never `verify=False`, `InsecureSkipVerify: true`, `rejectUnauthorized: false`, `-k`, or `sslmode=disable` in prod.
**Why:** Flat internal networks are where attackers move laterally.
**Verify:** Grep for the TLS-disable flags shows 0 hits; the mesh mTLS mode is `STRICT`.
**Ref:** NIST SP 800-207 (Zero Trust); CWE-295; CWE-319

---

## SRV-PROXY — Reverse proxy (Nginx / Caddy / Traefik / HAProxy / Apache)

#### SRV-PROXY-01 · MUST
**Rule:** Hide version banners: Nginx `server_tokens off;`, Apache `ServerTokens Prod` + `ServerSignature Off`, and remove `X-Powered-By` upstream headers (`proxy_hide_header X-Powered-By;`).
**Why:** It reduces fingerprinting.
**Verify:** `curl -sI` shows no versions.
**Ref:** CIS NGINX Benchmark; CIS Apache Benchmark; CWE-200

#### SRV-PROXY-02 · MUST
**Rule:** Set request limits and timeouts: `client_max_body_size`, `client_body_timeout`, `client_header_timeout`, `keepalive_timeout`, `large_client_header_buffers`, `proxy_read_timeout` (or the equivalents in Traefik/Caddy/HAProxy: `timeout client/server/http-request`).
**Why:** It limits slow-loris and resource-exhaustion DoS.
**Verify:** Config review; a slowhttptest run is mitigated.
**Ref:** CIS NGINX Benchmark §5; CWE-400

#### SRV-PROXY-03 · MUST
**Rule:** The proxy overwrites, not appends, client-IP headers (`proxy_set_header X-Forwarded-For $remote_addr` at the edge, or real_ip only from trusted CIDRs via `set_real_ip_from`). Apps trust only the proxy (API-CFG-03).
**Why:** It prevents IP spoofing.
**Verify:** A spoofed `X-Forwarded-For` doesn't reach the app logs.
**Ref:** CWE-348

#### SRV-PROXY-04 · MUST
**Rule:** Add the security headers (FE-HDR-01) at the proxy or edge with `always` (Nginx `add_header ... always;`) so they also apply to error responses. Be aware that Nginx `add_header` in a nested block replaces the inherited headers.
**Why:** It keeps the header policy consistent (XC-HDR-01).
**Verify:** `curl -sI https://<host>/does-not-exist` shows the full header set.
**Ref:** OWASP Secure Headers Project; CIS NGINX Benchmark

#### SRV-PROXY-05 · SHOULD
**Rule:** Rate-limit at the proxy as well (`limit_req_zone`/`limit_conn` in Nginx, the Traefik `RateLimit` middleware, HAProxy stick tables, Caddy rate-limit modules) for login and API paths.
**Why:** It is cheap first-line protection before the app.
**Verify:** Load test returns 429 or 503 from the proxy.
**Ref:** OWASP API Top 10 2023 API4

#### SRV-PROXY-06 · MUST
**Rule:** Block access to hidden and sensitive files (`location ~ /\.(?!well-known) { deny all; }`): `.git`, `.env`, backups (`*.bak`, `*.sql`, `*.zip`), and directory listing (`autoindex off`). Also return a plain 404 for `*.map` source maps (FE-BUILD-01) and for common scanner paths that don't exist in your stack (for example `/wp-admin`, `/wp-login.php`, `/xmlrpc.php`, `/phpmyadmin`, `/cgi-bin`).
**Why:** It prevents source and secret disclosure.
**Verify:** `curl -sI https://<host>/.git/config`, `/.env`, `/wp-login.php`, and `/<bundle>.js.map` all return 403 or 404.
**Ref:** CWE-538; CWE-548

#### SRV-PROXY-07 · MUST
**Rule:** Application servers listen only on loopback, a Unix socket, or a private interface. The reverse proxy or load balancer is the only public listener.
**Why:** A directly exposed app port skips the TLS, headers, rate limits, and WAF rules at the proxy.
**Verify:** `ss -tlnp` shows the app bound to `127.0.0.1`, a socket, or a private IP; an external probe of the app port fails.
**Ref:** CIS Controls v8 4.4; NIST SP 800-53 SC-7

#### SRV-PROXY-08 · MUST
**Rule:** Configure a catch-all default server for requests with an unknown `Host` header or with no or unknown SNI. It returns nothing (nginx `return 444;`, plus `ssl_reject_handshake on;` in the default TLS server, nginx ≥ 1.19.4) or a bare 403/421. Only explicitly configured hostnames reach the application.
**Why:** It blocks IP-based scanning, Host-header attacks, and your site being served under attacker-controlled domains.
**Verify:** `curl -sk -o /dev/null -w "%{http_code}" -H "Host: invalid.example" https://<origin-ip>/` prints `000` (connection closed) or 403/421; `openssl s_client -connect <origin-ip>:443 -servername invalid.example` fails the handshake.
**Ref:** nginx docs, `ssl_reject_handshake` (https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_reject_handshake, checked 2026-12-07); OWASP WSTG-INPV-17 (Host Header Injection); CWE-644

#### SRV-PROXY-09 · SHOULD
**Rule:** Allow only the HTTP methods each location needs (for example `GET`, `HEAD`, and `OPTIONS` for static sites) and return 405 for the rest. Disable `TRACE` everywhere.
**Why:** It reduces attack surface: unexpected verbs reaching handlers, and cross-site tracing.
**Verify:** `curl -X TRACE -I https://<host>/` and `curl -X PUT -I https://<host>/<static-path>` return 405.
**Ref:** CIS NGINX Benchmark; CIS Apache Benchmark; CWE-650

---

## SRV-BAN — Automated IP banning

#### SRV-BAN-01 · SHOULD · hosts you operate
**Rule:** On hosts you operate, run automated IP banning (fail2ban or CrowdSec) with jails for: SSH, reverse-proxy authentication failures, scanner-path probes, repeated 429 responses, and the application's structured authentication-failure log lines (login, OTP, MFA). Use incremental ban times (for example 1 h, doubling up to 1 week), sensible `findtime` and `maxretry`, an allowlist for admin IPs, and the systemd journal or a dedicated log file as the source. Test every filter against real log lines before enabling it.
**Why:** It cheaply removes brute-force and scanning noise and slows targeted attacks.
**Verify:** `fail2ban-client status` lists the jails; `fail2ban-regex <logfile> <filter>` matches real sample lines; a test IP gets banned and can be unbanned (`fail2ban-client set <jail> unbanip <ip>`).
**Ref:** CIS Controls v8 13.x; NIST SP 800-53 AC-7, SI-4; CWE-307

#### SRV-BAN-02 · MUST
**Rule:** Bans and rate limits act on the **real client IP**. The application emits a structured log line for every authentication failure, with the client IP (XC-LOG-01). The proxy derives the client IP only from trusted upstreams (the CDN's published IP ranges via `set_real_ip_from`, plus the CDN's client-IP header). The app's trusted-proxy hop count equals the actual number of proxies (API-CFG-03). Behind a CDN, or on a managed platform without host-level banning, ban at the edge instead (WAF rate-limiting rules or IP lists).
**Why:** With the wrong client IP, bans hit the proxy or CDN (blocking everyone), or attackers spoof `X-Forwarded-For` to dodge limits.
**Verify:** Trigger failed logins: the log line and the ban show your test client's IP, not the proxy's; a forged `X-Forwarded-For` doesn't change it; edge rules exist where there is no host firewall.
**Ref:** CWE-348; OWASP API Top 10 2023 API4

---

## SRV-CTR — Containers

#### SRV-CTR-01 · MUST
**Rule:** Containers run as a **non-root** user (`USER 10001` in the Dockerfile; `runAsNonRoot: true` in Kubernetes).
**Why:** It limits the impact of a container breakout and app compromise.
**Verify:** `docker inspect --format '{{.Config.User}}' <image>` isn't empty or `root`; Trivy or Checkov misconfiguration scans pass.
**Ref:** CIS Docker Benchmark 4.1; Kubernetes Pod Security Standards (Restricted)

#### SRV-CTR-02 · MUST
**Rule:** Use a **read-only root filesystem** (`--read-only`, `readOnlyRootFilesystem: true`) with explicit `tmpfs` or `emptyDir` mounts for writable paths.
**Why:** It blocks dropping persistent tools or modifying binaries.
**Verify:** Pod or compose spec review.
**Ref:** CIS Docker Benchmark 5.12; NSA/CISA Kubernetes Hardening Guide

#### SRV-CTR-03 · MUST
**Rule:** Drop all capabilities and add back only what's needed (`cap_drop: [ALL]`); set `no-new-privileges` (`allowPrivilegeEscalation: false`), the seccomp `RuntimeDefault` profile, and AppArmor or SELinux profiles.
**Why:** It minimizes kernel attack surface.
**Verify:** The spec includes these settings; `docker inspect` / `kubectl get pod -o yaml`.
**Ref:** CIS Docker Benchmark 5.3, 5.25; Pod Security Standards (Restricted)

#### SRV-CTR-04 · MUST
**Rule:** Use minimal base images (distroless, Chainguard/Wolfi, Alpine, `-slim`, or `scratch` for static Go), **pinned by digest** (`FROM image@sha256:...`), with multi-stage builds so build tools stay out of runtime images.
**Why:** Fewer packages mean fewer CVEs, and digest pins stop tag swaps.
**Verify:** `grep FROM Dockerfile` shows `@sha256:`; image size and package count reviewed.
**Ref:** CIS Docker Benchmark 4.x; SLSA; NIST SP 800-190

#### SRV-CTR-05 · MUST
**Rule:** Scan images in CI and in the registry (Trivy, Grype, or the registry's native scanning). Fail on fixable Critical or High findings, and rescan deployed images daily.
**Why:** New CVEs appear after deployment.
**Verify:** CI job (`trivy image --exit-code 1 --severity CRITICAL,HIGH --ignore-unfixed <image>`).
**Ref:** NIST SP 800-190 §4.1; CIS Docker Benchmark 4.4

#### SRV-CTR-06 · MUST
**Rule:** No secrets in images, layers, `ENV`, or `ARG`. Use BuildKit secrets (`RUN --mount=type=secret`) at build time and runtime secret injection. Add a `.dockerignore` that excludes `.env`, `.git`, and key files.
**Why:** Image layers are trivially extracted.
**Verify:** `trivy image --scanners secret <image>`; `docker history --no-trunc` shows no secrets.
**Ref:** CIS Docker Benchmark 4.10; CWE-798

#### SRV-CTR-07 · SHOULD
**Rule:** Sign images (cosign) and verify the signatures at deploy time or admission (XC-SUP-05, SRV-K8S-06).
**Why:** Only trusted images run.
**Verify:** `cosign verify` in the deploy pipeline; an admission policy exists.
**Ref:** SLSA; NIST SP 800-190

#### SRV-CTR-08 · MUST
**Rule:** Set CPU and memory limits (and pids-limit). Never mount the Docker socket (`/var/run/docker.sock`) into containers. No `--privileged`, no host network or PID or IPC namespaces unless justified and documented.
**Why:** These are container-escape and DoS vectors.
**Verify:** Compose or pod spec review; Checkov or kube-score checks pass.
**Ref:** CIS Docker Benchmark 5.4, 5.10, 5.31; Pod Security Standards (Baseline/Restricted)

#### SRV-CTR-09 · MUST
**Rule:** Account for container runtimes bypassing the host firewall: Docker and similar runtimes publish ports through their own NAT rules, which take effect before ufw or firewalld input rules. Bind published ports to loopback or a private interface (`"127.0.0.1:3000:3000"`) so only the reverse proxy is public, or enforce filtering in the `DOCKER-USER` chain. Apply this to development compose files too.
**Why:** A port the firewall seems to block can still be reachable from the internet through the runtime's rules.
**Verify:** `docker ps --format '{{.Names}} {{.Ports}}'` shows no `0.0.0.0:` or `[::]:` bindings except the proxy; an external `nmap -Pn -p <app-port> <host>` shows closed or filtered.
**Ref:** Docker docs (packet filtering and firewalls, DOCKER-USER chain); CIS Docker Benchmark 5.13

---

## SRV-K8S — Kubernetes

#### SRV-K8S-01 · MUST · Kubernetes
**Rule:** RBAC with least privilege: no `cluster-admin` bindings for apps or CI, namespace-scoped Roles, no wildcards on verbs or resources, and regular RBAC reviews.
**Why:** It limits the blast radius of a compromised pod or token.
**Verify:** `kubectl auth can-i --list --as=system:serviceaccount:<ns>:<sa>`; rbac-tool or kubescape report.
**Ref:** CIS Kubernetes Benchmark §5.1; NSA/CISA Kubernetes Hardening Guide

#### SRV-K8S-02 · MUST · Kubernetes
**Rule:** Apply **default-deny NetworkPolicies** (ingress and egress) per namespace, then explicit allows. The CNI must enforce policies (Calico, Cilium, or a managed equivalent).
**Why:** It stops lateral movement inside the cluster.
**Verify:** `kubectl get networkpolicy -A`; a connectivity test from a debug pod to a denied service fails.
**Ref:** CIS Kubernetes Benchmark §5.3; NSA/CISA Kubernetes Hardening Guide

#### SRV-K8S-03 · MUST · Kubernetes
**Rule:** Enforce **Pod Security Standards** through Pod Security Admission: `pod-security.kubernetes.io/enforce: restricted` on app namespaces (`baseline` only with a documented exception).
**Why:** It blocks privileged pods and host access by default.
**Verify:** `kubectl get ns --show-labels`; deploying a privileged pod is rejected.
**Ref:** Kubernetes Pod Security Standards; CIS Kubernetes Benchmark §5.2

#### SRV-K8S-04 · MUST · Kubernetes
**Rule:** Secrets: enable etcd encryption at rest with a **KMS provider** (or the managed equivalent), source secrets from an external manager (External Secrets Operator, Secrets Store CSI Driver), restrict `get/list` on Secrets, and never commit plaintext Secret manifests (use SOPS or Sealed Secrets if GitOps needs them).
**Why:** Base64 isn't encryption, and the default etcd setup stores secrets readable.
**Verify:** EncryptionConfiguration or the cloud KMS setting; `git grep "kind: Secret"` shows only sealed or encrypted manifests.
**Ref:** CIS Kubernetes Benchmark §1.2, §5.4; NSA/CISA Kubernetes Hardening Guide

#### SRV-K8S-05 · MUST · Kubernetes
**Rule:** Set `automountServiceAccountToken: false` unless the pod calls the API. Use dedicated service accounts per workload, and workload identity (IRSA, EKS Pod Identity, GKE Workload Identity, AKS Workload Identity) instead of static cloud keys.
**Why:** Stolen pod tokens are a common escalation path.
**Verify:** Pod spec review; no cloud keys in Secrets.
**Ref:** CIS Kubernetes Benchmark §5.1.5, §5.1.6

#### SRV-K8S-06 · SHOULD · Kubernetes
**Rule:** Run an admission policy engine (Kyverno, OPA Gatekeeper, or ValidatingAdmissionPolicy) that enforces image signatures (cosign), allowed registries, no `:latest`, resource limits, and labels.
**Why:** Policy as code keeps the cluster compliant over time.
**Verify:** Policies are listed; a non-compliant deployment is rejected.
**Ref:** NSA/CISA Kubernetes Hardening Guide; SLSA

#### SRV-K8S-07 · MUST · Kubernetes
**Rule:** The API server is private (or IP-restricted with SSO), audit logging is enabled and shipped, anonymous auth is disabled, and the cluster version is supported and kept up to date.
**Why:** The control plane is the crown jewel.
**Verify:** Cluster config (`gcloud`/`aws eks`/`az aks` describe); the audit-log sink.
**Ref:** CIS Kubernetes Benchmark §1.2, §3.2

#### SRV-K8S-08 · SHOULD · Kubernetes
**Rule:** Run `kube-bench` (CIS) and `kubescape`/`trivy k8s` regularly; harden nodes (kubelet `anonymous-auth=false`, `authorization-mode=Webhook`, read-only port disabled).
**Why:** It gives continuous configuration assurance.
**Verify:** Latest report attached; findings triaged.
**Ref:** CIS Kubernetes Benchmark §4

#### SRV-K8S-09 · MUST · Kubernetes
**Rule:** Run only maintained ingress and gateway controllers. The community `ingress-nginx` controller was retired by the Kubernetes project (best-effort maintenance ended in March 2026; no further releases or security fixes). Migrate to a maintained Gateway API implementation or a maintained ingress controller, and re-apply TLS, PQ group, header, and rate-limit settings there.
**Why:** An unmaintained edge component receives no security fixes, and it sits on the internet-facing path.
**Verify:** `kubectl get pods -A -o jsonpath='{..image}' | tr ' ' '\n' | grep -i ingress-nginx` returns nothing (or a documented migration date); the replacement's version is supported.
**Ref:** https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/ ; https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/ (checked 2026-12-08); CIS Kubernetes Benchmark

---

## SRV-CLOUD — Cloud accounts and IAM

#### SRV-CLOUD-01 · MUST
**Rule:** IAM least privilege (XC-PRIV-01): no root or owner usage day to day, no long-lived access keys for humans (use SSO), MFA on all humans and hardware MFA on root or break-glass accounts, and no wildcard admin roles for workloads.
**Why:** Cloud IAM is the perimeter.
**Verify:** IAM credential report; Access Analyzer, GCP IAM Recommender, or Azure Advisor findings resolved.
**Ref:** CIS AWS/GCP/Azure Foundations Benchmarks §1

#### SRV-CLOUD-02 · MUST
**Rule:** CI/CD authenticates to the cloud with **OIDC federation** (GitHub Actions OIDC to AWS, GCP, or Azure), using short-lived tokens scoped to the repo, branch, and environment. No static cloud keys in CI secrets.
**Why:** Static CI keys are a top leak source.
**Verify:** Workflow uses `id-token: write` plus the cloud login action; no `AWS_ACCESS_KEY_ID` secrets.
**Ref:** OWASP CICD-SEC-6; CIS Software Supply Chain Guide

#### SRV-CLOUD-03 · MUST
**Rule:** Enable account-wide audit logging (AWS CloudTrail in all regions with log-file validation, GCP Cloud Audit Logs including Data Access for sensitive services, Azure Activity Log plus diagnostic settings) to a protected, separate log account.
**Why:** You need forensics and detection for control-plane actions.
**Verify:** Trail or sink config; immutability (object lock) on the log bucket.
**Ref:** CIS AWS/GCP/Azure Foundations Benchmarks §3 (Logging)

#### SRV-CLOUD-04 · MUST
**Rule:** Block public access to object storage by default (S3 Block Public Access at the account level, GCS `publicAccessPrevention=enforced`, Azure `allowBlobPublicAccess=false`). Enable default encryption with KMS, and require TLS (`aws:SecureTransport`).
**Why:** Public buckets are a leading cause of data breaches.
**Verify:** Account-level settings; Prowler, ScoutSuite, or Steampipe report.
**Ref:** CIS AWS/GCP/Azure Foundations Benchmarks (storage sections)

#### SRV-CLOUD-05 · MUST
**Rule:** Require IMDSv2 on AWS (see API-SSRF-02), and use the equivalent metadata protections and workload identities on GCP and Azure.
**Why:** It mitigates SSRF-based credential theft.
**Verify:** AWS Config rule `ec2-imdsv2-check` passes.
**Ref:** CIS AWS Foundations Benchmark; CWE-918

#### SRV-CLOUD-06 · SHOULD
**Rule:** Enable the cloud security posture service (AWS Security Hub with CIS/FSBP + GuardDuty, GCP Security Command Center, Microsoft Defender for Cloud) and triage findings regularly.
**Why:** It gives continuous detection of misconfigurations and threats.
**Verify:** The service is enabled; triage cadence documented.
**Ref:** CIS Controls v8 4.x, 13.x

#### SRV-CLOUD-07 · MUST
**Rule:** Manage infrastructure as code (Terraform/OpenTofu, Pulumi, CloudFormation, Bicep, Helm), scan it in CI (Checkov, Trivy config, tfsec rules within Trivy), and review it through PRs. No console drift for prod.
**Why:** Code-reviewed, scanned infrastructure is reproducible and auditable.
**Verify:** CI job (`checkov -d infra/`); drift detection.
**Ref:** NIST SSDF PW.9; CIS Controls v8 4.1

#### SRV-CLOUD-08 · MUST · serverless
**Rule:** Serverless functions: one IAM role per function with minimal permissions, secrets from the secret manager (not plaintext environment variables in console or IaC), timeouts and concurrency limits set, function URLs or API endpoints with auth, and dependencies scanned.
**Why:** Function sprawl leads to over-privileged roles and leaked environment secrets.
**Verify:** IaC review; `aws lambda get-function-configuration` shows no secrets in `Environment`.
**Ref:** CIS AWS Foundations Benchmark; OWASP Serverless Top 10

#### SRV-CLOUD-09 · MUST · object storage
**Rule:** Object storage on any provider (hyperscaler or S3-compatible service) is private by default: no public buckets except dedicated public-asset buckets; bucket CORS allows only your own origins and the methods actually used; access keys are scoped to one bucket and the operations needed (XC-ACCT-02); and user files are reached only through short-lived presigned URLs (API-FILE-06, API-FILE-07).
**Why:** Public or over-shared buckets and wildcard CORS expose user files to anyone.
**Verify:** Anonymous `curl https://<bucket-endpoint>/<known-object>` returns 403; a CORS preflight with `Origin: https://evil.example` gets no `Access-Control-Allow-Origin`; key permissions are reviewed.
**Ref:** CIS AWS/GCP/Azure Foundations Benchmarks (storage); CWE-284; CWE-942

---

## SRV-WAF — Edge protection (WAF / DDoS / bots)

#### SRV-WAF-01 · SHOULD
**Rule:** Put internet-facing apps behind a WAF (Cloudflare WAF, AWS WAF, Cloud Armor, Azure Front Door WAF, or ModSecurity/Coraza with the OWASP CRS) with managed rule sets. Start in detection mode, then block.
**Why:** It provides virtual patching and blocks commodity attacks.
**Verify:** WAF policy attached; a test payload (`?q=<script>alert(1)</script>`) is blocked or logged.
**Ref:** OWASP Core Rule Set; PCI DSS 4.0 Req 6.4.2

#### SRV-WAF-02 · SHOULD
**Rule:** Use DDoS protection at the edge (CDN or cloud-native: Cloudflare, AWS Shield, Cloud Armor, Azure DDoS Protection) and keep origins reachable **only** from the CDN or LB (origin IP allowlist, authenticated origin pulls, or private connectivity such as Cloudflare Tunnel). If the hosting platform can't restrict source IPs, require a secret header or mTLS between the CDN and the origin, and reject requests without it at the proxy or app. Keep the origin address secret (SRV-DNS-05).
**Why:** An exposed origin bypasses every edge control.
**Verify:** A direct request to the origin IP is refused.
**Ref:** CIS Controls v8 13.x

#### SRV-WAF-03 · MAY
**Rule:** Enable bot management or challenges for abuse-prone flows (signup, login, checkout) where API-LOGIC-03 identifies a need.
**Why:** It reduces automated abuse.
**Verify:** Bot rules configured for the listed paths.
**Ref:** OWASP API Top 10 2023 API6; OWASP Automated Threats Handbook

---

## SRV-CDN — CDN and cache safety

#### SRV-CDN-01 · MUST · CDN/caching proxy
**Rule:** CDN and proxy caches never store private or personalized responses: authenticated and user-specific responses send `Cache-Control: private, no-store` (FE-HDR-01); cache rules bypass the cache when a session cookie or `Authorization` header is present; dynamic routes are never cached by file extension (web cache deception, for example `/account/profile.css`); responses with `Set-Cookie` aren't cached; and the cache key or `Vary` covers every input that changes the response.
**Why:** A cached private response leaks one user's data, including tokens, to everyone who requests the same URL.
**Verify:** While logged in, request `https://<host>/<private-path>/nonexistent.css` twice, then from a logged-out client: the response is never a cache HIT (`cf-cache-status`, `x-cache`, `age`) and never shows private data; CDN cache rules are reviewed.
**Ref:** CWE-524; CWE-525; OWASP WSTG-ATHN-06 (Browser Cache Weaknesses)

---

## SRV-PATCH — Patching and asset lifecycle

#### SRV-PATCH-01 · MUST
**Rule:** Define patch SLAs from risk: actively exploited vulnerabilities (CISA KEV) within days, for example ≤ 7 days on internet-facing systems; Critical ≤ 15 days; High ≤ 30 days. Track compliance.
**Why:** Exploitation now often follows disclosure within days.
**Verify:** Patch policy document; vulnerability-management dashboard SLA metrics.
**Ref:** CISA BOD 22-01 (KEV); PCI DSS 4.0 Req 6.3.3; CIS Controls v8 7.x

#### SRV-PATCH-02 · MUST
**Rule:** Keep an asset inventory (hosts, containers, domains, cloud accounts, third-party SaaS) with owners.
**Why:** You can't patch what you don't know you have.
**Verify:** The inventory source (CMDB, cloud asset inventory, or tags) is current.
**Ref:** CIS Controls v8 1, 2

#### SRV-PATCH-03 · MUST
**Rule:** Replace end-of-life software (OS, runtime, DB, framework) before EOL. Track EOL dates (endoflife.date).
**Why:** EOL software no longer gets security fixes.
**Verify:** The EOL list compared against the inventory; none past EOL without an exception.
**Ref:** CIS Controls v8 2.2; PCI DSS 4.0 Req 6.3
