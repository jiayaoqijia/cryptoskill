# 06 — Database rules

> Open this file when the intake includes **any data store**: PostgreSQL, MySQL/MariaDB, MongoDB, Redis/Valkey, Firebase/Firestore, Supabase, SQLite on servers, or managed equivalents (RDS, Cloud SQL, Atlas, and others).
> Rules tagged with a product apply only to it. For PQ TLS to databases and long-lived data encryption, open `07-pqc.md` §PQC-DB and §PQC-APP.

---

## DB-NET — Network isolation

#### DB-NET-01 · MUST
**Rule:** Databases are **not publicly reachable**. Put them in private subnets or a VPC, with no public IP, and access them through a private endpoint, PrivateLink, or VPC peering. For BaaS products (Supabase, Firebase, Atlas), enable the available network restrictions (Supabase network restrictions, Atlas IP access list without `0.0.0.0/0`).
**Why:** Internet-exposed databases are scanned and attacked constantly.
**Verify:** `nmap -Pn -p 5432,3306,27017,6379 <public-ip>` from outside shows closed or filtered; the cloud console shows "publicly accessible: false".
**Ref:** CIS PostgreSQL/MySQL/MongoDB Benchmarks; CIS AWS Foundations Benchmark (RDS); CIS Controls v8 12.2

#### DB-NET-02 · MUST
**Rule:** Allow DB connections only from the app hosts, pods, or security groups that need them (security-group-to-security-group rules, `pg_hba.conf` entries for specific CIDRs, MySQL `user@'host'`). Admin access goes through a bastion or zero-trust proxy.
**Why:** It limits who can even attempt authentication.
**Verify:** Security group or `pg_hba.conf` review; no `0.0.0.0/0` or `all all 0.0.0.0/0`.
**Ref:** CIS PostgreSQL Benchmark §3 (hba); CIS Controls v8 4.4

---

## DB-TLS — Encryption in transit

#### DB-TLS-01 · MUST
**Rule:** The server **requires TLS**: PostgreSQL `hostssl` lines only (no `host`) plus `ssl=on` and `ssl_min_protocol_version='TLSv1.2'`; MySQL `require_secure_transport=ON` and `tls_version=TLSv1.2,TLSv1.3`; MongoDB `net.tls.mode: requireTLS`; Redis `tls-port` with `port 0`; managed services set to force SSL (for example `rds.force_ssl=1`).
**Why:** Credentials and data otherwise travel in cleartext within the network.
**Verify:** A non-TLS connection attempt (`psql "sslmode=disable"`) is refused.
**Ref:** CIS PostgreSQL/MySQL/MongoDB Benchmarks; PCI DSS 4.0 Req 4.2; CWE-319

#### DB-TLS-02 · MUST
**Rule:** Clients **verify the server certificate and hostname**: PostgreSQL `sslmode=verify-full` with `sslrootcert`; MySQL `ssl-mode=VERIFY_IDENTITY`; Mongo `tls=true` (with no `tlsAllowInvalidCertificates` or `tlsInsecure`); Redis clients with CA verification. Use the provider CA bundle for managed DBs.
**Why:** `sslmode=require` encrypts but allows MITM.
**Verify:** Grep the connection strings and ORM config for `sslmode=require|prefer|disable`, `rejectUnauthorized: false`, and `tlsAllowInvalid`.
**Ref:** CWE-295; ASVS 5.0 V12

#### DB-TLS-03 · SHOULD
**Rule:** Where both the DB server and the client driver link a TLS library that supports hybrid groups (for example PostgreSQL ≥ 18 with `ssl_groups` and OpenSSL ≥ 3.5 on both server and libpq, or a JDK ≥ 27 JDBC client), enable **X25519MLKEM768** for DB connections. Otherwise mark the rule BLOCKED with the reason and rely on private networking (PQC-DB-01).
**Why:** DB traffic carries the most sensitive, longest-lived data (harvest-now-decrypt-later).
**Verify:** Server `SHOW ssl_groups;` (PostgreSQL 18); a packet capture or server-side TLS info shows the negotiated group (see PQC-DB-01).
**Ref:** NIST IR 8547; PostgreSQL 18 docs (`ssl_groups`); see 07-pqc.md

---

## DB-ENC — Encryption at rest

#### DB-ENC-01 · MUST
**Rule:** Enable storage encryption at rest for every DB, replica, snapshot, and backup (RDS/Cloud SQL/Azure SQL encryption with a **customer-managed KMS key** for sensitive data; MongoDB Atlas encryption at rest with your KMS; TDE for SQL Server or Oracle; LUKS or dm-crypt for self-hosted volumes).
**Why:** It protects against stolen disks, snapshots, and backups.
**Verify:** Instance description shows `StorageEncrypted: true` and a CMK ARN or ID; `lsblk -f` shows `crypto_LUKS` on self-hosted volumes.
**Ref:** PCI DSS 4.0 Req 3.5; HIPAA §164.312(a)(2)(iv); CIS cloud benchmarks (database sections)

#### DB-ENC-02 · MUST · sensitive data
**Rule:** Use **field-level (application-level) encryption** for highly sensitive columns (national IDs, health data, bank details, secrets, and PAN if stored at all): envelope encryption with per-record or per-tenant DEKs wrapped by a KMS KEK, AES-256-GCM with associated data (table + column + row ID), using a vetted library (AWS Encryption SDK, Google Tink, MongoDB CSFLE or Queryable Encryption, pgcrypto only with keys **outside** the DB). Store an algorithm or version ID with each ciphertext (crypto-agility, PQC-AGI-02).
**Why:** Disk encryption doesn't protect against SQL injection, stolen DB credentials, or DBAs.
**Verify:** A sample row shows a versioned ciphertext envelope; the keys live in the KMS; the DB user can't decrypt without the KMS.
**Ref:** ASVS 5.0 V14, V11; PCI DSS 4.0 Req 3.5.1; OWASP Cryptographic Storage Cheat Sheet

#### DB-ENC-03 · SHOULD
**Rule:** For lookups on encrypted fields, use **blind indexes** (HMAC-SHA-256 with a separate key, truncated as needed) or a product feature such as MongoDB Queryable Encryption. Never use deterministic encryption of low-entropy fields without a risk analysis.
**Why:** It allows equality search without decrypting or leaking plaintext patterns.
**Verify:** Schema shows `*_bidx` columns; the HMAC key is separate from the encryption key.
**Ref:** OWASP Cryptographic Storage Cheat Sheet; CWE-327

#### DB-ENC-04 · MUST
**Rule:** Rotate keys: KMS KEK rotation enabled (annual or per policy), DEK re-wrapping without full re-encryption, and a documented re-encryption job for algorithm changes (for example the move to a hybrid PQ envelope, PQC-APP-03).
**Why:** It limits key exposure and enables algorithm migration.
**Verify:** KMS rotation setting; the re-wrap job and runbook.
**Ref:** NIST SP 800-57 Pt1 Rev5; PCI DSS 4.0 Req 3.7

---

## DB-PRIV — Accounts and privileges

#### DB-PRIV-01 · MUST
**Rule:** The application connects with a **least-privilege role**: DML only on its tables, no DDL, no superuser, `rds_superuser`, `SUPER`, or `root`, no `CREATE`/`DROP`, no `FILE` privilege (MySQL), and no `pg_read_server_files` or `pg_execute_server_program` (PostgreSQL).
**Why:** It limits the damage from SQL injection or stolen credentials.
**Verify:** `\du` + `\dp` in psql; MySQL `SHOW GRANTS FOR 'app'@'%';`; Mongo `db.getUser('app')`.
**Ref:** CIS PostgreSQL Benchmark §4; CIS MySQL Benchmark §4; CWE-250

#### DB-PRIV-02 · MUST
**Rule:** Use separate roles for **migrations** (DDL, used only by CI or the deploy job), the **app runtime** (DML), **read-only analytics or BI**, and **humans** (individual named accounts with SSO or IAM auth, never shared).
**Why:** Separation of duties and accountability.
**Verify:** Role list; the deploy pipeline uses the migration role only during migration.
**Ref:** NIST SP 800-53 AC-5, AC-6

#### DB-PRIV-03 · MUST
**Rule:** Remove or lock default and sample accounts and databases (MySQL anonymous users and the `test` DB; Mongo without auth). Set strong unique passwords, or better, **IAM database authentication** (RDS IAM auth, Cloud SQL IAM, Entra ID for Azure).
**Why:** Default accounts are the first thing attackers try.
**Verify:** `SELECT user,host FROM mysql.user WHERE user='';` returns 0 rows; IAM auth is enabled where available.
**Ref:** CIS MySQL Benchmark §3; CIS MongoDB Benchmark §2

#### DB-PRIV-04 · MUST
**Rule:** DB credentials come from the secret manager, with rotation (AWS Secrets Manager rotation, Vault database secrets engine with **dynamic credentials**), never from source or images.
**Why:** It gives short-lived, auditable credentials.
**Verify:** App config reads the credential from the manager or the IAM token; rotation is enabled.
**Ref:** XC-SEC-02; CWE-798

---

## DB-QRY — Query safety

#### DB-QRY-01 · MUST
**Rule:** All queries are parameterized (see API-INJ-01). Stored procedures and functions must not build dynamic SQL from parameters without `format('%I', ...)` / `quote_ident` / `quote_literal` (PostgreSQL) or prepared statements (MySQL). Any `SECURITY DEFINER` function sets `search_path` explicitly.
**Why:** Injection can also live inside the database.
**Verify:** Grep migrations for `EXECUTE` with concatenation; `SECURITY DEFINER` functions include `SET search_path = pg_catalog, public` (or a stricter value).
**Ref:** CWE-89; PostgreSQL docs (Writing SECURITY DEFINER Functions Safely)

---

## DB-RLS — Row-level security (PostgreSQL / Supabase)

#### DB-RLS-01 · MUST · PostgreSQL multi-tenant
**Rule:** For multi-tenant or per-user tables, enable **row-level security** (`ALTER TABLE t ENABLE ROW LEVEL SECURITY; ALTER TABLE t FORCE ROW LEVEL SECURITY;`) with policies keyed on the session tenant or user (`current_setting('app.tenant_id')::uuid` set per transaction by the app, or `auth.uid()` in Supabase). The app role must **not** have `BYPASSRLS` and must not own the tables (or use `FORCE`).
**Why:** It is defense in depth for tenant isolation when the app forgets a `WHERE` (API-AUTHZ-06).
**Verify:** `SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class WHERE relkind='r' AND relnamespace='public'::regnamespace;` shows true for tenant tables; a cross-tenant query test returns 0 rows.
**Ref:** PostgreSQL docs (Row Security Policies); OWASP API Top 10 2023 API1; CWE-639

#### DB-RLS-02 · MUST · Supabase
**Rule:** Supabase: **RLS is enabled on every table in exposed schemas** (`public` and any schema exposed via the Data API) with explicit policies for `select`/`insert`/`update`/`delete` that use `auth.uid()` (wrapped as `(select auth.uid())` for performance) and `to authenticated`. The `service_role` key and the secret API keys are **never** in client code (only the anon or publishable key). Views use `security_invoker = true` (PostgreSQL 15+). `SECURITY DEFINER` functions don't live in exposed schemas.
**Why:** Without RLS, the anon key gives read and write access to the whole table over the REST API.
**Verify:** Supabase Security Advisor (Dashboard → Advisors) shows no "RLS disabled in public" or "security definer view" findings; `grep -R "service_role" src/ app/` shows 0 hits in client code; anon-key REST calls for another user's rows return `[]`.
**Ref:** Supabase docs (Row Level Security, API keys, Database Advisors); OWASP API Top 10 2023 API1

#### DB-RLS-03 · MUST
**Rule:** Test RLS policies automatically: pgTAP or SQL tests that `SET ROLE` / set JWT claims and assert visibility per role and tenant, run in CI against a disposable DB.
**Why:** Policy bugs are silent.
**Verify:** CI job output shows the RLS tests passing.
**Ref:** NIST SSDF PW.8; ASVS 5.0 V8

---

## DB-FB — Firebase / Firestore / Realtime Database / Cloud Storage

#### DB-FB-01 · MUST · Firebase
**Rule:** Security Rules never allow open access (`allow read, write: if true;` or `if request.time < timestamp.date(...)` test-mode rules). Every rule requires `request.auth != null` **and** an ownership or role check (`request.auth.uid == resource.data.ownerId`, custom claims for roles). Apply this to Firestore, Realtime Database, **and** Cloud Storage.
**Why:** Open rules expose the entire database to anyone with the (public) config.
**Verify:** `firestore.rules`, `database.rules.json`, and `storage.rules` reviewed; the Firebase console shows no "insecure rules" warning.
**Ref:** Firebase Security Rules docs; OWASP API Top 10 2023 API1; CWE-284

#### DB-FB-02 · MUST · Firebase
**Rule:** Unit-test the rules with the **Firebase Emulator Suite** (`@firebase/rules-unit-testing`) in CI: allowed and denied cases for each collection, role, and owner/non-owner combination.
**Why:** Rules are code, and they regress.
**Verify:** CI job runs `firebase emulators:exec "npm test"`, and the tests pass.
**Ref:** Firebase docs (Test Security Rules); NIST SSDF PW.8

#### DB-FB-03 · SHOULD · Firebase
**Rule:** Enable **Firebase App Check** (Play Integrity, App Attest or DeviceCheck, reCAPTCHA Enterprise) with enforcement on Firestore, RTDB, Storage, and Functions.
**Why:** It reduces abuse from scripts using your public config.
**Verify:** App Check enforcement is on in the console; metrics show verified requests.
**Ref:** Firebase App Check docs; MASVS-RESILIENCE-2

#### DB-FB-04 · MUST · Firebase
**Rule:** Rules validate the **data shape** on writes (`request.resource.data.keys().hasOnly([...])`, type and size checks), and privileged fields (`role`, `credits`, `isAdmin`) can only be changed by the Admin SDK or Cloud Functions.
**Why:** It prevents mass assignment through client SDKs.
**Verify:** An emulator test that tries to write a `role` field is denied.
**Ref:** OWASP API Top 10 2023 API3; CWE-915

---

## DB-REDIS — Redis / Valkey

#### DB-REDIS-01 · MUST · Redis
**Rule:** Enable authentication with **ACL users** (Redis ≥ 6): disable or restrict the `default` user (`user default off`), give each app its own user with minimal command categories and key patterns (`~app:* +@read +@write -@dangerous`), and set strong passwords from the secret manager.
**Why:** Unauthenticated Redis leads to data theft and RCE (via `CONFIG SET dir` / module load).
**Verify:** `redis-cli ACL LIST`; `redis-cli -h <host> PING` without auth returns `NOAUTH`.
**Ref:** Redis docs (ACL, Security); CWE-306

#### DB-REDIS-02 · MUST · Redis
**Rule:** Bind to private interfaces, keep `protected-mode yes`, enable TLS (`tls-port`, `port 0`, client certificate verification where possible), and never expose 6379 to the internet.
**Why:** Exposed Redis is mass-exploited.
**Verify:** `CONFIG GET bind` / `protected-mode` (from an admin session); external scan.
**Ref:** Redis Security docs; CIS Controls v8 4.4

#### DB-REDIS-03 · MUST · Redis
**Rule:** Block dangerous commands for app users through ACLs (`-@dangerous`, `-CONFIG`, `-DEBUG`, `-MODULE`, `-FLUSHALL`, `-FLUSHDB`, `-KEYS` (use `SCAN`), `-SCRIPT` unless needed). Prefer ACLs over the legacy `rename-command`.
**Why:** It limits the impact of a compromised app credential.
**Verify:** As the app user, `CONFIG GET *` returns `NOPERM`.
**Ref:** Redis docs (ACL categories)

---

## DB-MONGO — MongoDB

#### DB-MONGO-01 · MUST · MongoDB
**Rule:** `security.authorization: enabled`, SCRAM-SHA-256 or x.509 or OIDC (Atlas) authentication, `net.bindIp` set to private addresses, and least-privilege built-in or custom roles per app (no `root`, `dbAdminAnyDatabase`, or `readWriteAnyDatabase` for apps).
**Why:** Unauthenticated MongoDB instances keep getting wiped and held for ransom.
**Verify:** `db.adminCommand({getCmdLineOpts:1})`; `db.getUsers()`.
**Ref:** CIS MongoDB Benchmark §2–§3; MongoDB Security Checklist

#### DB-MONGO-02 · MUST · MongoDB
**Rule:** Disable server-side JavaScript (`security.javascriptEnabled: false`) unless required, and never pass user input to `$where`, `$function`, `$accumulator`, or `mapReduce` (API-INJ-02).
**Why:** It removes the server-side code-injection surface.
**Verify:** Config review.
**Ref:** MongoDB Security Checklist; CWE-943

---

## DB-MYSQL — MySQL / MariaDB

#### DB-MYSQL-01 · MUST · MySQL
**Rule:** `require_secure_transport=ON`, `local_infile=OFF`, `secure_file_priv` set to a dedicated directory (or `NULL`), `skip_symbolic_links`, no anonymous users, no remote `root`, and `default_authentication_plugin` / `authentication_policy` set to `caching_sha2_password`.
**Why:** It closes common MySQL file-read and privilege paths.
**Verify:** `SHOW VARIABLES LIKE 'local_infile';` and similar; the CIS MySQL checks.
**Ref:** CIS MySQL Benchmark; CWE-250

---

## DB-BAK — Backups

#### DB-BAK-01 · MUST
**Rule:** DB backups and snapshots are encrypted (KMS), copied to a **separate account or project and region**, and protected with immutability or object lock (AWS Backup Vault Lock, GCS bucket lock, Azure immutable storage) and restricted deletion permissions.
**Why:** Attackers and ransomware go after backups first.
**Verify:** Backup plan config; vault lock enabled; cross-account copy exists.
**Ref:** XC-BAK-01; CIS Controls v8 11.3; PCI DSS 4.0 Req 3.5

#### DB-BAK-02 · MUST
**Rule:** Run **restore tests** on a schedule (at least quarterly): restore into an isolated environment, run integrity checks (row counts, checksums, app smoke test), and record the time to restore compared with the RTO.
**Why:** Untested backups fail when you need them.
**Verify:** Restore test log with date, duration, and results.
**Ref:** XC-BAK-02; CIS Controls v8 11.5

#### DB-BAK-03 · SHOULD
**Rule:** Enable point-in-time recovery (WAL archiving or PITR on managed services) with retention that matches the RPO.
**Why:** It recovers from logical corruption and malicious deletes.
**Verify:** PITR enabled; retention days documented.
**Ref:** CIS Controls v8 11.2

---

## DB-AUD — Database audit logging

#### DB-AUD-01 · MUST
**Rule:** Enable DB audit logging for authentication events, DDL, privilege changes, and access to sensitive tables (pgaudit for PostgreSQL, the MySQL Enterprise Audit or MariaDB audit plugin, MongoDB auditing (Enterprise or Atlas), cloud DB audit features), shipped to central logs (XC-LOG-04).
**Why:** It gives forensics and insider-abuse detection.
**Verify:** `SHOW shared_preload_libraries;` includes `pgaudit` and `pgaudit.log` is configured, or the equivalent; logs arrive in the SIEM.
**Ref:** PCI DSS 4.0 Req 10.2; HIPAA §164.312(b); CIS PostgreSQL Benchmark §3

#### DB-AUD-02 · SHOULD
**Rule:** Alert on anomalous DB activity: bulk reads of sensitive tables, logins from new sources, failed-auth bursts, privilege grants, and `DROP`/`TRUNCATE` on prod.
**Why:** It detects exfiltration and destruction early.
**Verify:** Alert rules exist and have been tested.
**Ref:** NIST CSF 2.0 DE.CM

---

## DB-RET — Retention, deletion and non-prod data

#### DB-RET-01 · MUST
**Rule:** Implement the retention schedule (XC-DATA-02) with automated deletion or anonymization jobs (TTL indexes, partition drops, scheduled jobs), and log the deletions.
**Why:** It is a legal requirement (GDPR storage limitation, Egypt PDPL) and reduces breach impact.
**Verify:** Job code and schedule; a sample shows no records past retention.
**Ref:** GDPR Art. 5(1)(e); Egypt PDPL Law 151/2020; ASVS 5.0 V14

#### DB-RET-02 · MUST
**Rule:** Support data-subject erasure across primary DBs, replicas, caches, search indexes, analytics, and backups. For backups, use **crypto-shredding** (per-user or per-tenant DEKs that are destroyed on erasure), or document the backup expiry window.
**Why:** Erasure has to actually work everywhere the data lives.
**Verify:** An erasure test for a synthetic user across all stores; the key-destruction log.
**Ref:** GDPR Art. 17; ASVS 5.0 V14

#### DB-RET-03 · MUST
**Rule:** Don't use production personal data in dev, test, or staging. Use synthetic data or irreversibly masked or anonymized copies, and give non-prod databases separate credentials and networks.
**Why:** Non-prod environments are less protected and frequently leak.
**Verify:** Data-seeding pipeline review; non-prod DB sample check.
**Ref:** GDPR Art. 25, 32; PCI DSS 4.0 Req 6.5.5; ISO 27001:2022 A.8.33

#### DB-RET-04 · MUST
**Rule:** Before launch, and after every load or acceptance test in production, remove test and demo data, test users, seeded admin accounts, default or test credentials, and test configuration (for example test locations, coupons, or price tiers). Seed scripts refuse to run against production.
**Why:** Test accounts often have weak passwords or elevated roles, and test data pollutes analytics and can leak.
**Verify:** Query production for known test markers (test email domains, seed IDs, flagged accounts) → 0 rows; the seed script exits when the environment is production; the admin account list matches real staff.
**Ref:** PCI DSS 4.0 Req 6.5.6; CIS Controls v8 4.7, 5.3; ISO 27001:2022 A.8.33

---

## DB-CFG — Database server configuration

#### DB-CFG-01 · MUST
**Rule:** Run a supported, patched DB version (PostgreSQL major version in support, MySQL LTS, MongoDB supported release, Redis or Valkey supported). Apply minor or security updates within the patch SLA (SRV-PATCH-01). Disable or remove unused extensions, plugins, and features (for example PostgreSQL `untrusted` languages; MySQL plugins).
**Why:** DB CVEs are often remote and critical.
**Verify:** `SELECT version();` compared against the vendor's support policy; the extension list has been reviewed.
**Ref:** CIS PostgreSQL/MySQL/MongoDB Benchmarks; CIS Controls v8 7.x
