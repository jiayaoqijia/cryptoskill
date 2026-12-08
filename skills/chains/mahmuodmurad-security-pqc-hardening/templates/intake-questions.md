# Intake questionnaire

> **Agent instructions**
> - Ask these questions **before any action** (no code changes, no scans that modify anything). Reading the repo to *pre-fill suggested answers* is allowed, but the user must confirm them. **Never assume the stack.**
> - Ask in **groups** (one message or one structured-question call per group, A → D). Offer the multiple-choice options and always allow "Other / not sure".
> - In Claude Code, use the structured question tool (AskUserQuestion) where it's available, with a maximum of 4 questions per call. Split the groups below into several calls. In Codex or other agents, present a numbered list and ask the user to reply with the option letters.
> - If the user answers "not sure", record the **safer default** shown in *[default: …]* and mark it as an assumption in the coverage matrix header.
> - Record every answer in the coverage-matrix header. The answers decide which reference files to open and which rule IDs are relevant.

---

## Group A — What are we working on?

**A1. Project type** (choose all that apply)
- a) Mobile app
- b) Web frontend
- c) Backend / API
- d) Full stack (several of the above)
- e) Internal tool (employees only)
- f) SaaS / multi-tenant product
- g) Other: ___

**A2. Scope of this run** *[default: b]*
- a) **Audit only.** Report findings and change nothing.
- b) **Audit + fix.** Fix step by step, with your confirmation at each step.
- c) **Greenfield setup.** Set up a new project securely from the start.

**A3. Which parts of the repo or system are in scope?** (paths, services, environments; *[default: whole repo, non-prod environments only]*)

---

## Group B — Stack per layer (choose all that apply; "none" is fine)

**B1. Mobile**
- a) Flutter
- b) React Native (bare / Expo)
- c) Native iOS (Swift / SwiftUI)
- d) Native Android (Kotlin / Java)
- e) None
- f) Other: ___

**B2. Web frontend**
- a) React (SPA: Vite / CRA)
- b) Next.js
- c) Vue / Nuxt
- d) Angular
- e) Other (Svelte / SvelteKit, Remix, Astro, server-rendered templates): ___
- f) None

**B3. Backend**
- a) Node.js: Express / NestJS / Fastify (circle one)
- b) Python: FastAPI / Django / Flask
- c) Go
- d) Java / Kotlin: Spring Boot
- e) .NET (ASP.NET Core)
- f) PHP: Laravel
- g) Serverless functions only (Lambda / Cloud Functions / Workers)
- h) BaaS only (Firebase / Supabase, no custom backend)
- i) Other: ___
- Also: **GraphQL?** yes / no · **WebSockets / real-time?** yes / no · **Webhooks (incoming or outgoing)?** yes / no · **File uploads?** yes / no (direct-to-storage / presigned? yes / no) · **Payments or in-app purchases?** yes / no
- Also: **One-time codes by SMS, email, or voice?** yes / no · **Push notifications?** yes / no · **AI / LLM features (chat, RAG, agents, tool calling)?** yes / no · **Admin / staff / back-office panel?** yes / no · **Unauthenticated endpoints that store data (error reports, contact forms, telemetry)?** yes / no

**B4. Database / data stores**
- a) PostgreSQL
- b) MySQL / MariaDB
- c) MongoDB
- d) Redis / Valkey
- e) Firebase (Firestore / RTDB / Storage)
- f) Supabase
- g) Other (SQL Server, DynamoDB, Elasticsearch, …): ___

**B5. Hosting / infrastructure**
- a) AWS
- b) GCP
- c) Azure
- d) VPS / bare metal
- e) Docker (Compose)
- f) Kubernetes (managed or self-hosted)
- g) Serverless
- h) Cloudflare (CDN / WAF / Workers / Tunnel)
- i) Other (Vercel, Netlify, Fly.io, Render, Heroku): ___
- Also: **reverse proxy?** Nginx / Caddy / Traefik / HAProxy / Apache / cloud LB only
- Also: **custom domain?** yes / no (registrar and DNS provider: ___) · **does the domain send email?** yes / no · **CDN or WAF in front of the origin?** yes / no · **object storage (S3-compatible)?** yes / no · **do you have shell access to the hosts?** yes / no (managed platform only)
- Also: **VPN or tunnels?** none / IPsec (IKEv2) / WireGuard / commercial or cloud VPN gateway · **ingress / gateway controller on Kubernetes?** ___
- Also: **which provider accounts exist** (code host, CI, cloud/PaaS, registrar/DNS, CDN, email, storage, payments, app stores), and is MFA on for each? (XC-ACCT-01)

---

## Group C — Identity, data, and obligations

**C1. Auth model** (choose all that apply)
- a) Server sessions (cookies)
- b) JWT (self-issued)
- c) OAuth 2.0 / OIDC (own authorization server or IdP)
- d) Passkeys / WebAuthn
- e) Third-party: Firebase Auth / Auth0 / Clerk / Cognito / Supabase Auth / Entra ID / Keycloak
- f) API keys for machine clients
- g) Other: ___

**C2. Data sensitivity** (choose all that apply)
- a) Personal data (PII)
- b) Payments / card data
- c) Health data
- d) Government / public-sector data
- e) Children's data
- f) Files / user uploads
- g) Credentials / secrets of third parties
- h) None of the above (public data only)

**C3. Compliance targets** (choose all that apply) *[default: a, plus GDPR if any EU users]*
- a) None / not sure
- b) GDPR
- c) PCI DSS 4.0
- d) HIPAA
- e) SOC 2
- f) ISO 27001
- g) Local law, e.g. **Egypt Personal Data Protection Law 151/2020** (name it): ___
- h) Other (CCPA/CPRA, LGPD, DPDP India, NIS2, DORA, FedRAMP): ___

**C4. Data confidentiality lifetime.** How many years must this data stay confidential if someone recorded it today? (This drives PQC priority: "harvest now, decrypt later".) *[default: c]*
- a) < 1 year (ephemeral)
- b) 1–5 years
- c) 5–10 years
- d) 10–25 years (health, financial, legal, identity)
- e) > 25 years / indefinitely (government, genomic, state secrets)

---

## Group D — PQC ambition and constraints

**D1. PQC ambition** *[default: b if C4 ≥ c, else a]*
- a) **Inventory + crypto-agility only.** Build the CBOM, make algorithms swappable, and enable PQ only where it's already the default.
- b) **Hybrid PQ TLS everywhere possible.** Edge, internal services, SSH, and DB connections.
- c) **(b) + hybrid PQ for app-level encryption and signatures.** Envelope encryption for stored data, plus a signing roadmap.
- d) **Full CNSA 2.0 alignment.** ML-KEM-1024, ML-DSA-87, AES-256, SHA-384, with the NSA timelines.

**D2. Minimum supported client platforms**
- iOS minimum: ___ (iOS 26+ is required for system hybrid PQ TLS)
- Android minSdk: ___
- Browsers: evergreen only / must support old browsers (list): ___
- Runtime versions pinned? (Node ___, Python ___, Go ___, JDK ___, .NET ___, PHP ___)

**D3. Are FIPS 140-3 validated crypto modules required?**
- a) Yes (US federal or regulated)
- b) No
- c) Not sure *[default: b, flagged as NEEDS-USER-DECISION]*

**D4. Performance and size limits.** Any limits on handshake latency, bundle or APK size, payload size, or embedded or IoT devices? ___

**D5. CI/CD tool**
- a) GitHub Actions
- b) GitLab CI
- c) Azure Pipelines
- d) Bitbucket Pipelines
- e) Jenkins
- f) CircleCI
- g) None yet
- h) Other: ___

**D6. Change-control preferences**
- May I run commands that install dev tools or scanners locally? yes / no
- May I commit changes (on a new branch)? yes / no *[default: no, leave changes uncommitted]*
- Which environments may I touch? local only / staging / production (**production requires explicit per-change approval**)

---

## After the intake: confirm back

Summarize the answers in 5–10 lines. List the reference files you'll open, the excluded layers with reasons, and the first three planned steps. **Wait for the user to confirm** before starting the audit.
