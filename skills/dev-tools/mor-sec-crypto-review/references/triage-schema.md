# triage.json: your judgment, in the shape emit.py reads

Every field is optional; `emit.py` falls back to defaults and auto-detection. Asset ids (`alg:RSA-2048`, `proto:tls:deploy/nginx/nginx.conf`, `cert:<fp16>`, `key:<path>:<line>`, `lib:<eco>:<name>`) and finding ids (`F3a9c1e07`) come from `scan.json`. A finding id is a hash of the file, rule, algorithm and line text, so it survives line shifts and unrelated changes; it changes only when that line is edited or the file is renamed, which is when a dismissal deserves a second look. `emit.py` prints a WARNING for any id in triage.json that matches nothing in scan.json: fix those before trusting the report.

```json
{
  "profile": {
    "regimes": ["NIST", "EU", "UK"],
    "data_shelf_life_years": 10,
    "signature_lifetime_years": 1,
    "crqc_year": 2032,
    "org_lead_time_years": 1,
    "sensitive_data": true,
    "fips_required": "no",
    "confirmed_by_user": true,
    "assumptions": ["Card PANs retained 7 years + legal hold; internet-facing API"]
  },
  "dismiss": {
    "F3a9c1e07": "RS256 in a third-party token verification allow-list (we don't issue these)",
    "F51d20b8c": "MD5 used for a cache key, non-security"
  },
  "asset_overrides": {
    "alg:RSA-2048": {
      "usage": "Signs 1-hour JWT access tokens (api-java) and the KMS token-signing key",
      "function": "authentication",
      "effort": "M", "blocker": "library-upgrade", "phase": 3, "owner": "@acme/payments-java",
      "notes": "Same key family also used by ACM cert; split in roadmap"
    },
    "alg:ECDH": {"usage": "Ledger session key agreement with partner banks", "data_shelf_life_years": 10, "high_risk": true, "effort": "L", "blocker": "partner-interop", "phase": 2},
    "cert:c24297f334b6657e": {"usage": "Internal root CA for service mTLS, valid to 2046", "effort": "L", "blocker": "pki-rollout", "phase": 3}
  },
  "summary": {
    "headline": "Payments traffic is harvestable today; hybrid TLS is mostly an upgrade away",
    "exec_summary_md": "4–7 sentences for executives (see SKILL.md).",
    "key_risks": ["Partner ledger links use ECDH on data kept 10 years", "A private signing key is committed to the repo"]
  },
  "prerequisites": [
    {"title": "Partner TLS 1.3 support", "status": "missing", "detail": "2 of 5 partner banks are TLS 1.2-only per ops"}
  ],
  "roadmap": [
    {
      "phase": 0, "name": "Stop the bleeding", "window": "Jan–Mar 2027",
      "goal": "No Critical findings; CBOM gate in CI.",
      "items": [
        {
          "title": "Rotate and purge committed signing key",
          "assets": ["key:secrets/dev-signing.key:1"], "effort": "S", "blocker": "config", "owner": "@acme/platform",
          "detail_md": "Rotate in KMS, remove with git filter-repo, enable secret scanning.",
          "acceptance": "Key revoked; scan shows no private-key findings; secret scanning enabled"
        }
      ]
    }
  ],
  "diffs": [
    {
      "title": "Enable hybrid PQ key exchange on the Go gateway",
      "asset": "proto:tls:services/gateway-go/main.go", "file": "services/gateway-go/main.go",
      "rationale": "Removing the TLS 1.2 cap and the P-256-only curve list lets Go >= 1.24 negotiate X25519MLKEM768 by default.",
      "interop_risk": "Clients without TLS 1.3 still connect via TLS 1.2 (MinVersion unchanged). Canary behind the LB; watch handshake errors.",
      "diff": "--- a/services/gateway-go/main.go\n+++ b/services/gateway-go/main.go\n@@ -13,5 +13,3 @@\n \treturn &tls.Config{\n \t\tMinVersion:       tls.VersionTLS12,\n-\t\tMaxVersion:       tls.VersionTLS12,\n-\t\tCurvePreferences: []tls.CurveID{tls.CurveP256},\n \t}\n"
    }
  ],
  "vendor_asks": [
    {"vendor": "AWS", "dependency": "ACM public certificate for api.acme.example", "question": "When will ACM issue ML-DSA or MTC certificates? Which ALB policy gives X25519MLKEM768 + TLS 1.3 under FIPS?", "assets": ["alg:RSA-2048"]}
  ]
}
```

## Field notes
- `profile.regimes` keys: `NIST`, `USFED`, `CNSA2`, `ASD`, `EU`, `UK`, `CA` (aliases such as "cnsa 2.0" and "dora" are accepted).
- `asset_overrides.*` keys used by the engine: `usage`, `function` (confidentiality/authentication/integrity/other), `quantum_status`, `data_shelf_life_years`, `migration_years`, `effort` (S/M/L/XL), `blocker`, `phase`, `target` (overrides the recommended replacement), `owner` (string or list), `high_risk` (bool), `classical_fallback` (bool), `upstream_fixture` (bool; see risk-model.md), `regime_category` (code-signing/network/web/os/general, for CNSA dates), `severity` (last resort), `notes`.
- `roadmap[].items[].assets` must be ids that exist in scan.json; each item becomes `issues/NN-<title>.md`.
- `diffs[].diff` is a unified diff string. Write it against the real file content you read, keep it minimal, and make it apply with `git apply`.
- Write triage.json with your file-writing tool or a small script, not an unquoted shell heredoc: backticks in the text would run as commands.
- Leave out sections you have nothing real for. An empty roadmap renders a "Claude should add one" placeholder, which is a signal you skipped work.
