#!/usr/bin/env python3
"""crypto-review renderer & risk engine (stdlib only).

  python emit.py render scan.json [--triage triage.json] [--previous old.cdx.json] --out DIR
  python emit.py portfolio DIR1 DIR2 ... --out DIR

render writes: cbom.cdx.json (CycloneDX 1.6 CBOM), findings.sarif, report.md, report.html, summary.json,
               issues/NN-*.md (one per roadmap item), delta.md (when --previous is given).
Risk (severity, Mosca exposure, regulatory deadline) is computed deterministically here from scan facts plus the
profile/overrides Claude records in triage.json, so repeated runs and portfolio rollups stay comparable.
"""
import argparse, datetime, html, json, os, re, sys, uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cryptodb import classify, replacement, CONFIDENTIALITY_PRIMITIVES

TODAY = datetime.date.today()
SEV_ORDER = ["Critical", "High", "Medium", "Low", "Info"]
EFFORT_YEARS = {"S": 0.25, "M": 0.75, "L": 1.5, "XL": 3.0}

# Regulatory regimes. Each: label, rule(asset_ctx) -> (year, why). Keep in sync with references/regimes.md.
# asset_ctx keys: family, qs, cbits, function ('confidentiality'|'authentication'|'integrity'|'other'),
#                 category ('code-signing'|'network'|'web'|'os'|'general'), high_risk (bool)
NOT_APPROVED = {"Argon2", "scrypt", "bcrypt", "Serpent", "Twofish", "Camellia", "SM4", "Whirlpool", "RIPEMD"}
PQ_FAMS = ("ML-KEM", "ML-DSA", "Hybrid-KEM", "SLH-DSA", "FN-DSA", "LMS", "XMSS")


def _asym(a):
    return a["qs"] in ("vulnerable", "broken") and a["function"] in ("confidentiality", "authentication")


def _nist(a):
    # IR 8547 final (2026-10-27): every quantum-vulnerable public-key scheme deprecated after 2030, disallowed after 2035
    if a["family"] in ("DES", "RC4", "MD5", "Blowfish") or (a["family"] == "SHA-1"):
        return 2030, "NIST: 112-bit symmetric (3DES) disallowed 2030; SHA-1 out of FIPS modules after 2030; MD5/DES/RC4 already disallowed"
    if _asym(a):
        return 2030, "NIST IR 8547 (final): quantum-vulnerable public-key crypto deprecated after 2030, disallowed after 2035"
    return None


def _usfed(a):
    if _asym(a):
        if a["function"] == "confidentiality":
            return 2030, "EO 14412 / OMB M-26-15: PQC key establishment for high-value/high-impact systems by 2030-12-31 (TLS 1.3 by 2030-01-02)"
        return 2031, "EO 14412 / OMB M-26-15: PQC signatures for high-value/high-impact systems by 2031-12-31"
    return None


def _cnsa(a):
    cat = a["category"]
    year, why = {"code-signing": (2030, "software/firmware signing"), "network": (2030, "traditional networking equipment"),
                 "web": (2033, "web browsers/servers/cloud services"), "os": (2033, "operating systems")}.get(cat, (2033, "custom/legacy & niche equipment"))
    if a["qs"] in ("vulnerable", "broken", "weakened") or (a["family"] in ("SHA-2", "AES") and a["qsl"] < 4):
        return year, f"CNSA 2.0: {why} exclusively CNSA 2.0 by {year} (AES-256, SHA-384/512, ML-KEM-1024, ML-DSA-87)"
    if a["family"] in PQ_FAMS and (a["qsl"] < 5 or a["family"] in ("Hybrid-KEM", "SLH-DSA", "FN-DSA")):
        return year, f"CNSA 2.0: only pure ML-KEM-1024 / ML-DSA-87 (LMS/XMSS for firmware) are compliant; hybrids, 768/65 sets and SLH-DSA are not"
    return None


def _asd(a):
    if _asym(a):
        return 2030, "ASD ISM: cease traditional asymmetric cryptography by end of 2030"
    if a["family"] in ("AES", "SHA-2", "SHA-3") and a["qsl"] < 4 and a["family"] != "SHA-3" or a["family"] in ("DES", "RC4", "MD5", "SHA-1", "Blowfish"):
        return 2030, "ASD ISM: AES-128/192 and SHA-224/256 not approved beyond 2030 (AES-256, SHA-384/512)"
    if a["family"] in ("ML-KEM", "ML-DSA", "Hybrid-KEM") and a["qsl"] < 5:
        return 2030, "ASD ISM: ML-KEM-768 / ML-DSA-65 not approved beyond 2030 (use ML-KEM-1024, ML-DSA-87)"
    return None


def _eu(a):
    if _asym(a):
        return (2030, "EU coordinated PQC roadmap: high-risk use cases & critical infrastructure by end of 2030") if a["high_risk"] else \
               (2035, "EU coordinated PQC roadmap: medium-risk use cases by 2035")
    return None


def _uk(a):
    if _asym(a):
        return (2031, "UK NCSC: highest-priority migrations complete by 2031 (discovery by 2028)") if a["high_risk"] else \
               (2035, "UK NCSC: all migrations complete by 2035")
    return None


def _canada(a):
    if _asym(a):
        return (2031, "Canada ITSM.40.001: high-priority systems by end of 2031") if a["high_risk"] else \
               (2035, "Canada ITSM.40.001: remaining systems by end of 2035")
    return None


REGIMES = {"NIST": ("NIST IR 8547", _nist), "USFED": ("US EO 14412/OMB M-26-15", _usfed), "CNSA2": ("CNSA 2.0", _cnsa),
           "ASD": ("ASD ISM", _asd), "EU": ("EU PQC Roadmap", _eu), "UK": ("UK NCSC", _uk), "CA": ("Canada ITSM.40.001", _canada)}
REGIME_ALIASES = {"nist": "NIST", "nist ir 8547": "NIST", "fips": "NIST", "cnsa": "CNSA2", "cnsa2": "CNSA2",
                  "cnsa 2.0": "CNSA2", "asd": "ASD", "asd ism": "ASD", "ism": "ASD", "eu": "EU", "dora": "EU",
                  "uk": "UK", "ncsc": "UK", "uk ncsc": "UK", "usfed": "USFED", "omb": "USFED",
                  "eo 14412": "USFED", "us federal": "USFED", "ca": "CA", "canada": "CA", "itsm": "CA"}


# ------------------------------------------------------------------------------------------------------------
def load(p):
    with open(p) as fh:
        return json.load(fh)


def function_of(asset, occ=()):
    t, prim, fam = asset.get("asset_type"), asset.get("primitive"), asset.get("family")
    fns = {f.get("crypto_function") for f in occ}
    if t == "algorithm" and fam in ("RSA", "EC"):  # dual-use families: decide from how call sites use the key
        if fns & {"encrypt", "decrypt", "keyderive", "encapsulate"}:
            return "confidentiality"
        if fns & {"sign", "verify"} or any(re.search(r"SIGN|sign|cert|jwt|RS256", f.get("snippet", "")) for f in occ):
            return "authentication"
    if t == "protocol":
        return "confidentiality"  # protocols matter for their key exchange (HNDL)
    if t == "certificate":
        return "authentication"
    if t == "related-crypto-material":
        return "authentication" if asset.get("material_type") != "secret-key" else "confidentiality"
    if t == "library":
        return "other"
    if prim in CONFIDENTIALITY_PRIMITIVES or fam in ("RSA",) and prim == "pke":
        return "confidentiality"
    if prim == "signature" or fam in ("ECDSA", "EdDSA", "DSA", "EC"):
        return "authentication"
    if prim in ("hash", "mac"):
        return "integrity"
    return "other"


def years_until(date_s):
    try:
        d = datetime.date.fromisoformat(date_s)
        return max(0.0, (d - TODAY).days / 365.25)
    except Exception:
        return None


def assess(scan, triage):
    prof = dict(triage.get("profile") or {})
    regimes = [REGIME_ALIASES.get(r.lower(), r) for r in (prof.get("regimes") or ["NIST"])]
    regimes = [r for r in regimes if r in REGIMES]
    strength = "cnsa" if "CNSA2" in regimes else "asd" if "ASD" in regimes else "default"
    crqc_year = int(prof.get("crqc_year") or 2032)
    shelf = float(prof.get("data_shelf_life_years") or 5)
    sig_life = float(prof.get("signature_lifetime_years") or 1)
    sensitive = bool(prof.get("sensitive_data", bool(scan.get("signals", {}).get("sensitive_data"))))
    dismissed = triage.get("dismiss") or {}
    overrides = triage.get("asset_overrides") or {}
    findings = [f for f in scan["findings"] if f["id"] not in dismissed]
    by_asset = {}
    for f in findings:
        by_asset.setdefault(f["asset_id"], []).append(f)
    out = []
    for a in scan["assets"]:
        occ = by_asset.get(a["id"])
        if not occ:
            continue
        o = overrides.get(a["id"], {})
        alg = classify(a.get("algorithm") or "")
        fn = o.get("function") or function_of(a, occ)
        contexts = {f["context"] for f in occ}
        prod = bool(contexts & {"prod", "ci", "vendored"})
        qs = o.get("quantum_status") or a.get("quantum_status", "unknown")
        is_secret = a.get("secret") or any(f["category"] == "secret" for f in occ)
        is_ca = bool(a.get("is_ca"))
        cat = o.get("regime_category") or ("code-signing" if re.search(r"(?i)firmware|code.?sign|release.?sign|cosign|sigstore", " ".join(f["file"] for f in occ) + str(o.get("usage", ""))) else
                                           "web" if a.get("asset_type") == "protocol" else "general")
        # Mosca: X (secrecy/trust lifetime) + Y (migration time) > Z (years to CRQC) => exposed
        if fn == "confidentiality":
            x = float(o.get("data_shelf_life_years", shelf))
        elif a.get("asset_type") == "certificate":
            x = years_until(a.get("not_after")) or 0.0
            if is_ca:
                x = max(x, 10.0)
        else:
            x = float(o.get("data_shelf_life_years", sig_life))
        effort = o.get("effort") or ("L" if is_ca or a.get("asset_type") == "protocol" and len(occ) > 3 else
                                     "S" if is_secret else "M")
        y = float(o.get("migration_years", EFFORT_YEARS.get(effort, 0.75) + float(prof.get("org_lead_time_years", 1.0))))
        z = max(0.0, crqc_year - TODAY.year)
        margin = round(x + y - z, 1)
        exposed = margin > 0 and qs in ("vulnerable", "broken")
        high_risk = bool(o.get("high_risk", sensitive and fn == "confidentiality" and prod) or is_ca or cat == "code-signing")
        ctx = dict(family=alg.get("family") or a.get("family") or "", qs=qs, cbits=a.get("classical_security_bits") or alg.get("cbits") or 0,
                   qsl=a.get("nist_quantum_security_level", alg.get("qsl", 0)) or 0, function=fn, category=cat, high_risk=high_risk)
        deadlines = []
        for r in regimes:
            res = REGIMES[r][1](ctx)
            if res:
                deadlines.append(dict(regime=REGIMES[r][0], year=res[0], why=res[1]))
        deadline = min(deadlines, key=lambda d: d["year"]) if deadlines else None

        # severity
        tls_cap = any(f["rule_id"] in ("go-tls-version", "py-ssl-minmax", "js-tls-version", "rs-tls12-only", "cs-sslproto")
                      and f["algorithm"] == "TLSv1.2" and f.get("tls_bound") != "min" for f in occ)
        if is_secret:
            sev = "Critical" if prod else "High"
        elif qs == "safe":
            # quantum-safe but not an approved algorithm where approval is required (FIPS 140-3 / CNSA 2.0)
            approval_gap = (alg.get("family") or a.get("family")) in NOT_APPROVED and \
                (strength == "cnsa" or str(prof.get("fips_required", "")).lower() in ("yes", "true", "likely", "required"))
            if approval_gap:
                occ = [dict(f, note=f.get("note") or f"{a.get('algorithm')} is quantum-safe but not FIPS 140-3/CNSA-approved; blocks validation.") for f in occ]
            sev = "Medium" if (deadlines or approval_gap) else "Info"  # PQC but below the regime floor, or unapproved
        elif qs == "broken":
            sev = "Critical" if (prod and fn == "confidentiality") else "High"
        elif qs == "vulnerable":
            if fn == "confidentiality":
                sev = "Critical" if (exposed and sensitive and prod) else "High"
            elif fn == "authentication":
                sev = "High" if (is_ca or cat == "code-signing" or exposed) else "Medium"
            elif a.get("asset_type") == "library":
                sev = "Medium"
            else:
                sev = "Medium"
            if tls_cap and sev == "Medium":  # a TLS 1.2 cap raises severity, never lowers a Critical
                sev = "High"
        elif qs == "weakened":
            sev = "Medium" if strength != "default" else "Low"
        else:
            sev = "Low" if a.get("asset_type") == "library" else "Medium"
        if not prod and not is_secret and sev in ("Critical", "High", "Medium"):
            sev = SEV_ORDER[SEV_ORDER.index(sev) + 1]  # test/example/docs context downgrade
        if o.get("classical_fallback") and sev in ("Critical", "High"):
            sev = "Medium"  # hybrid already preferred; this classical group only serves clients that can't do PQ
        if o.get("upstream_fixture") and is_secret:
            sev = "Low"  # test key in a third-party project the user deploys but doesn't develop; not in the shipped artefact
        sev = o.get("severity", sev)
        dl_years = (deadline["year"] - TODAY.year) if deadline else 15
        score = (100 - 20 * SEV_ORDER.index(sev)) + min(10, max(-10, margin * 2)) + max(0, 10 - dl_years)
        owners = sorted({w for f in occ for w in (f.get("owners") or [])})
        out.append(dict(
            id=a["id"], name=a.get("name"), asset_type=a.get("asset_type"), algorithm=a.get("algorithm"),
            quantum_status=qs, function=fn, severity=sev, score=round(score, 1),
            mosca=dict(x_years=round(x, 1), y_years=round(y, 1), z_years=z, margin=margin, exposed=exposed),
            deadline=deadline, all_deadlines=deadlines, effort=effort, blocker=o.get("blocker"),
            phase=o.get("phase"), target=o.get("target") or (replacement(dict(alg, primitive="signature") if fn == "authentication" and alg.get("family") in ("RSA", "EC") else alg, strength) if a.get("asset_type") != "library"
                                                            else (f"Upgrade to >= {a['pqc_from']}" if a.get("pqc_from") else "Replace with a PQC-capable library")),
            usage=o.get("usage"), notes=o.get("notes"), owners=o.get("owner", owners) if isinstance(o.get("owner"), list) else ([o["owner"]] if o.get("owner") else owners),
            contexts=sorted(contexts), occurrences=occ, raw=a,
            why=list(dict.fromkeys(f["note"] for f in occ if f.get("note")))[:3],
        ))
    out.sort(key=lambda r: -r["score"])
    return out, dict(regimes=[REGIMES[r][0] for r in regimes], strength=strength, crqc_year=crqc_year,
                     data_shelf_life_years=shelf, signature_lifetime_years=sig_life, sensitive=sensitive,
                     fips=prof.get("fips_required", "unknown"), assumptions=prof.get("assumptions", []),
                     confirmed=prof.get("confirmed_by_user", False), dismissed=dismissed)


# ------------------------------------------------------------------------------------------------------------
# CycloneDX 1.6 CBOM
# ------------------------------------------------------------------------------------------------------------
FN_MAP = {"keygen": "keygen", "sign": "sign", "verify": "verify", "encrypt": "encrypt", "decrypt": "decrypt",
          "digest": "digest", "keyderive": "keyderive", "encapsulate": "encapsulate", "other": "other", "unknown": "unknown"}
PURL_TYPE = {"npm": "npm", "pypi": "pypi", "go": "golang", "maven": "maven", "cargo": "cargo", "nuget": "nuget", "system": "generic"}


def param_set(name):
    m = re.search(r"-(\d+)$", name or "")
    return m.group(1) if m else None


def cbom(scan, rows, meta):
    comps, refs = [], set()

    def props(r):
        p = [("crypto-review:quantumStatus", r["quantum_status"]), ("crypto-review:severity", r["severity"]),
             ("crypto-review:function", r["function"]), ("crypto-review:target", r["target"]),
             ("crypto-review:moscaExposed", str(r["mosca"]["exposed"]).lower())]
        if r["deadline"]:
            p.append(("crypto-review:deadline", f"{r['deadline']['year']} ({r['deadline']['regime']})"))
        if r["owners"]:
            p.append(("crypto-review:owners", " ".join(r["owners"])))
        return [{"name": k, "value": str(v)} for k, v in p if v is not None]

    def evidence(r):
        return {"occurrences": [{"location": f["file"], "line": f["line"],
                                 "additionalContext": f"{f['rule_id']}; context={f['context']}"} for f in r["occurrences"][:200]]}

    def alg_component(name, ref=None, fns=None, extra_props=None):
        c = classify(name)
        ref = ref or f"alg:{name}"
        if ref in refs:
            return ref
        refs.add(ref)
        ap = {"primitive": c["primitive"] if c["primitive"] != "unknown" else "other",
              "executionEnvironment": "software-plain-ram", "implementationPlatform": "generic",
              "certificationLevel": ["none"], "cryptoFunctions": sorted(set(fns or ["unknown"])),
              "classicalSecurityLevel": c["cbits"], "nistQuantumSecurityLevel": c["qsl"]}
        if param_set(name):
            ap["parameterSetIdentifier"] = param_set(name)
        if c.get("curve"):
            ap["curve"] = c["curve"]
        if name == "AES-ECB":
            ap["mode"] = "ecb"
        comp = {"type": "cryptographic-asset", "bom-ref": ref, "name": name,
                "cryptoProperties": {"assetType": "algorithm", "algorithmProperties": ap}}
        if c["oid"]:
            comp["cryptoProperties"]["oid"] = c["oid"]
        if extra_props:
            comp.update(extra_props)
        comps.append(comp)
        return ref

    for r in rows:
        a, t = r["raw"], r["asset_type"]
        if t == "algorithm":
            fns = [FN_MAP.get(f["crypto_function"], "other") for f in r["occurrences"]]
            alg_component(r["algorithm"], r["id"], fns, {"properties": props(r), "evidence": evidence(r)})
        elif t == "certificate":
            key_ref = alg_component(a.get("key_algorithm") or "unknown")
            sig_ref = alg_component(a.get("signature_algorithm") or "unknown")
            refs.add(r["id"])
            comps.append({"type": "cryptographic-asset", "bom-ref": r["id"], "name": r["name"],
                          "cryptoProperties": {"assetType": "certificate", "certificateProperties": {
                              "subjectName": f"CN={a.get('subject_cn')}", "issuerName": "self-signed" if a.get("self_signed") else None,
                              "notValidBefore": f"{a.get('not_before')}T00:00:00Z" if a.get("not_before") else None,
                              "notValidAfter": f"{a.get('not_after')}T00:00:00Z" if a.get("not_after") else None,
                              "signatureAlgorithmRef": sig_ref, "subjectPublicKeyRef": key_ref,
                              "certificateFormat": "X.509", "certificateExtension": os.path.splitext(r["occurrences"][0]["file"])[1].lstrip(".") or "pem"}},
                          "properties": props(r) + [{"name": "crypto-review:sha256", "value": a.get("sha256_fingerprint", "")},
                                                    {"name": "crypto-review:isCA", "value": str(bool(a.get("is_ca"))).lower()}],
                          "evidence": evidence(r)})
        elif t == "related-crypto-material":
            ar = alg_component(a.get("algorithm") or "unknown") if a.get("algorithm") not in (None, "unknown") else None
            rcm = {"type": "private-key" if a.get("material_type") == "private-key" else "other", "format": "PEM"}
            if ar:
                rcm["algorithmRef"] = ar
            refs.add(r["id"])
            comps.append({"type": "cryptographic-asset", "bom-ref": r["id"], "name": r["name"],
                          "cryptoProperties": {"assetType": "related-crypto-material", "relatedCryptoMaterialProperties": rcm},
                          "properties": props(r) + [{"name": "crypto-review:secretExposure", "value": "committed-to-repository"}],
                          "evidence": evidence(r)})
        elif t == "protocol":
            obs = a.get("observed") or []
            vers = sorted({o.replace("TLSv", "") for o in obs if o.startswith("TLSv")})
            pref = [alg_component(o) for o in obs if not o.startswith(("TLSv", "SSL"))]
            ptype = r["id"].split(":")[1]
            refs.add(r["id"])
            pp = {"type": {"tls": "tls", "ssh": "ssh", "ike": "ikev2", "wireguard": "other"}.get(ptype, "other")}
            if vers:
                pp["version"] = ",".join(vers)
            if pref:
                pp["cryptoRefArray"] = pref
            comps.append({"type": "cryptographic-asset", "bom-ref": r["id"], "name": r["name"],
                          "cryptoProperties": {"assetType": "protocol", "protocolProperties": pp},
                          "properties": props(r) + [{"name": "crypto-review:pqHybridEnabled", "value": str(bool(a.get("pq_hybrid_enabled"))).lower()},
                                                    {"name": "crypto-review:observed", "value": ", ".join(a.get("observed") or [])}],
                          "evidence": evidence(r)})
        elif t == "library":
            refs.add(r["id"])
            ver = a.get("version") if a.get("version") not in (None, "unpinned") else None
            pkg = a.get("package") or a.get("name")
            purl = None
            if a.get("ecosystem") in PURL_TYPE:
                ns_name = pkg.replace(":", "/") if a["ecosystem"] == "maven" and ":" in pkg else pkg
                purl = f"pkg:{PURL_TYPE[a['ecosystem']]}/{ns_name}" + (f"@{ver}" if ver else "")
            comp = {"type": "library", "bom-ref": r["id"], "name": pkg, "properties": props(r) + [
                {"name": "crypto-review:pqcReady", "value": str(a.get("pqc_ready")).lower()},
                {"name": "crypto-review:pqcFrom", "value": str(a.get("pqc_from"))}, {"name": "crypto-review:note", "value": a.get("note", "")}],
                    "evidence": evidence(r)}
            if ver:
                comp["version"] = ver
            if purl:
                comp["purl"] = purl
            comps.append(comp)
    # strip None values
    def clean(x):
        if isinstance(x, dict):
            return {k: clean(v) for k, v in x.items() if v is not None}
        if isinstance(x, list):
            return [clean(v) for v in x]
        return x
    repo = scan["repo"]
    name = (repo.get("remote") or repo.get("path") or "repository").rstrip("/").split("/")[-1].removesuffix(".git")
    lib_refs = [r["id"] for r in rows if r["asset_type"] == "library"]
    return clean({
        "bomFormat": "CycloneDX", "specVersion": "1.6", "serialNumber": f"urn:uuid:{uuid.uuid4()}", "version": 1,
        "metadata": {"timestamp": scan["scanned_at"],
                     "tools": {"components": [{"type": "application", "name": "crypto-review", "version": scan["scanner"]["version"]}]},
                     "component": {"type": "application", "bom-ref": "repo", "name": name,
                                   "version": (repo.get("commit") or "")[:12] or None,
                                   "externalReferences": [{"type": "vcs", "url": repo["remote"]}] if repo.get("remote") else None},
                     "properties": [{"name": "crypto-review:regimes", "value": ", ".join(meta["regimes"])},
                                    {"name": "crypto-review:crqcYearAssumption", "value": str(meta["crqc_year"])}]},
        "components": comps,
        "dependencies": [{"ref": "repo", "dependsOn": lib_refs, "provides": [c["bom-ref"] for c in comps if c["type"] == "cryptographic-asset"]}],
    })


# ------------------------------------------------------------------------------------------------------------
# SARIF 2.1.0
# ------------------------------------------------------------------------------------------------------------
def sarif(scan, rows):
    level = {"Critical": "error", "High": "error", "Medium": "warning", "Low": "note", "Info": "note"}
    rules, results = {}, []
    for r in rows:
        if r["severity"] == "Info":
            continue
        rid = f"pqc/{r['asset_type']}/{(r['algorithm'] or r['raw'].get('name') or 'asset').replace(' ', '_')}"
        rules.setdefault(rid, {"id": rid, "name": rid.split("/")[-1],
                               "shortDescription": {"text": f"{r['quantum_status']} cryptography: {r['algorithm'] or r['name']}"},
                               "help": {"text": f"Target: {r['target']}"},
                               "properties": {"tags": ["cryptography", "post-quantum", r["quantum_status"]]}})
        for f in r["occurrences"]:
            msg = f"{r['severity']}: {r['algorithm'] or r['name']} is {r['quantum_status']}. Target: {r['target']}."
            if r["deadline"]:
                msg += f" Deadline {r['deadline']['year']} ({r['deadline']['regime']})."
            if f.get("note"):
                msg += " " + f["note"]
            results.append({"ruleId": rid, "level": level[r["severity"]], "message": {"text": msg},
                            "locations": [{"physicalLocation": {"artifactLocation": {"uri": f["file"]},
                                                                "region": {"startLine": max(1, f["line"])}}}],
                            "properties": {"security-severity": {"Critical": "9.5", "High": "8.0", "Medium": "5.5", "Low": "3.0"}[r["severity"]]}})
    return {"$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0",
            "runs": [{"tool": {"driver": {"name": "crypto-review", "version": scan["scanner"]["version"],
                                          "informationUri": "https://cyclonedx.org/capabilities/cbom/", "rules": list(rules.values())}},
                      "results": results}]}


# ------------------------------------------------------------------------------------------------------------
# Reports
# ------------------------------------------------------------------------------------------------------------
def auto_prereqs(scan, rows):
    """Prerequisites detected from facts; Claude's triage.prerequisites are merged on top."""
    out = []
    caps = [f for r in rows for f in r["occurrences"] if f["rule_id"] in ("go-tls-version", "py-ssl-minmax", "js-tls-version", "rs-tls12-only", "cs-sslproto", "nginx-protocols", "apache-protocol", "iac-lb-policy", "iac-cf-minproto", "iac-min-tls", "envoy-tls", "java-sslcontext") and f["algorithm"] in ("TLSv1.2", "TLSv1.1", "TLSv1.0", "SSLv3")
            and not (f.get("tls_bound") == "min" and f["algorithm"] == "TLSv1.2")]  # a 1.2 floor doesn't stop TLS 1.3
    if caps:
        out.append(dict(title="TLS 1.3 everywhere (hybrid PQ key exchange is TLS 1.3-only)", status="missing",
                        detail="Endpoints pinned to or allowing TLS <= 1.2: " + ", ".join(sorted({f"{f['file']}:{f['line']}" for f in caps})[:8])))
    pins = [f for r in rows for f in r["occurrences"] if f["rule_id"] in ("go-curve-prefs", "nginx-curves", "nginx-confcmd-groups", "apache-curves", "c-groups", "js-ecdhcurve", "envoy-curves", "openssl-cnf", "rs-rustls-provider") and f["algorithm"] not in ("X25519MLKEM768", "SecP256r1MLKEM768", "SecP384r1MLKEM1024")]
    if pins:
        out.append(dict(title="Remove classical-only group pinning / providers", status="missing",
                        detail="Explicit group lists or providers that exclude hybrid ML-KEM: " + ", ".join(sorted({f"{f['file']}:{f['line']}" for f in pins})[:8])))
    libs = [r for r in rows if r["asset_type"] == "library" and r["raw"].get("pqc_ready") is False]
    if libs:
        out.append(dict(title="Upgrade or replace crypto libraries without PQC support", status="missing",
                        detail="; ".join(f"{r['raw']['name']} {r['raw'].get('version')} -> {r['target']}" for r in libs[:10])))
    old_imgs = [b for b in scan.get("base_images", []) if b.get("pqc_ready") is False]
    if old_imgs:
        out.append(dict(title="Base images ship OpenSSL < 3.5 (no ML-KEM)", status="missing",
                        detail="; ".join(f"{b['image']} (OpenSSL {b['openssl']}) in {b['file']}" for b in old_imgs)))
    notes = scan.get("runtime_pqc_notes") or {}
    if scan.get("runtimes"):
        out.append(dict(title="Runtime versions with native PQC", status="review",
                        detail="; ".join(f"{r['runtime']} {r['version']} ({r['file']})" for r in scan["runtimes"][:10]) +
                               (". " + " ".join(notes.values()) if notes else "")))
    behind = []
    floor = {"go": "1.24", "java": "27", "node": "24.7", "dotnet": "10.0"}
    for r in scan.get("runtimes") or []:
        f = floor.get(r["runtime"])
        v = re.findall(r"\d+(?:\.\d+)*", str(r["version"]))
        if f and v and tuple(map(int, v[0].split("."))) < tuple(map(int, f.split("."))):
            behind.append(f"{r['runtime']} {r['version']} < {f} ({r['file']}:{r['line']})" +
                          (" (the go.mod 'go' line sets GODEBUG defaults: raise it, not just the toolchain)" if r["runtime"] == "go" and r["file"].endswith("go.mod") else ""))
    if behind:
        out.insert(0, dict(title="Upgrade runtimes to versions with native PQC / hybrid TLS", status="missing", detail="; ".join(behind)))
    out.append(dict(title="Crypto-agility: centralise algorithm choice behind config/provider abstraction", status="review",
                    detail=f"{sum(len(r['occurrences']) for r in rows if r['asset_type'] == 'algorithm')} hard-coded algorithm call sites across "
                           f"{len({f['file'] for r in rows for f in r['occurrences']})} files."))
    out.append(dict(title="PKI/HSM/KMS readiness for ML-DSA and ML-KEM", status="review",
                    detail="Confirm CA software, HSM firmware and cloud KMS support ML-DSA keys and certificate profiles before Phase 2."))
    return out


def md_table(head, rows):
    esc = lambda s: str(s if s is not None else "").replace("|", "\\|").replace("\n", " ")
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(esc(c) for c in r) + " |" for r in rows])


def loc(r, n=3):
    o = [f"`{f['file']}:{f['line']}`" for f in r["occurrences"][:n]]
    return ", ".join(o) + (f" (+{len(r['occurrences']) - n})" if len(r["occurrences"]) > n else "")


def counts(rows):
    c = {s: 0 for s in SEV_ORDER}
    for r in rows:
        c[r["severity"]] += 1
    return c


def hndl(rows):
    """Assets whose protected data is harvestable now and outlives the CRQC horizon (Mosca exposed, confidentiality)."""
    return sum(1 for r in rows if r["mosca"]["exposed"] and r["function"] == "confidentiality")


def posture(rows):
    """0 (worst) .. 100 (fully PQC-ready) readiness score for trend tracking."""
    w = {"Critical": 10, "High": 5, "Medium": 2, "Low": 0.5, "Info": 0}
    risky = sum(w[r["severity"]] for r in rows)
    total = len(rows) + 3  # smoothing: a tiny inventory with one finding must not read as 0/100
    return max(0, round(100 - min(100, 100 * risky / (total * 5))))


def build_report_md(scan, rows, meta, triage, prereqs, delta):
    repo = scan["repo"]
    name = (repo.get("remote") or repo.get("path") or "").rstrip("/").split("/")[-1].removesuffix(".git")
    c = counts(rows)
    s = triage.get("summary") or {}
    L = []
    L.append(f"# Post-Quantum Crypto Review: {name}\n")
    L.append(f"_Scanned {scan['scanned_at']} · commit `{(repo.get('commit') or 'n/a')[:12]}` · {scan['stats']['files_scanned']} files · "
             f"regimes: {', '.join(meta['regimes']) or 'n/a'} · CRQC planning assumption: {meta['crqc_year']}_\n")
    L.append("## 1. Executive summary\n")
    if s.get("headline"):
        L.append(f"**{s['headline']}**\n")
    if s.get("exec_summary_md"):
        L.append(s["exec_summary_md"].strip() + "\n")
    else:
        crit_high = [r for r in rows if r["severity"] in ("Critical", "High")]
        L.append(f"{len(rows)} cryptographic assets inventoried; **{c['Critical']} Critical, {c['High']} High**. "
                 f"{hndl(rows)} assets are exposed to harvest-now-decrypt-later under the stated assumptions.\n")
        if crit_high:
            L.append("Top risks:\n" + "\n".join(f"- **{r['severity']}**: {r['name']} ({loc(r, 1)}) → {r['target']}" for r in crit_high[:5]) + "\n")
    earliest = min((r["deadline"]["year"] for r in rows if r["deadline"]), default=None)
    L.append(f"**PQC readiness score: {posture(rows)}/100** · earliest regulatory deadline: **{earliest or 'n/a'}** · "
             f"HNDL-exposed assets: **{hndl(rows)}**\n")
    for k in s.get("key_risks") or []:
        L.append(f"- {k}")
    L.append("\n### Risk at a glance\n")
    L.append(md_table(["Severity", "Count"], [[k, v] for k, v in c.items()]))
    fn_counts = {}
    for r in rows:
        if r["severity"] != "Info":
            fn_counts.setdefault(r["function"], {x: 0 for x in SEV_ORDER})[r["severity"]] += 1
    L.append("\n" + md_table(["Function", "Critical", "High", "Medium", "Low"], [[f, v["Critical"], v["High"], v["Medium"], v["Low"]] for f, v in fn_counts.items()]))
    L.append("\n### Assumptions (Mosca X + Y > Z)\n")
    L.append(f"- Data shelf life (X): **{meta['data_shelf_life_years']} years**; signature/trust lifetime default: {meta['signature_lifetime_years']} years")
    L.append(f"- CRQC planning year (Z anchor): **{meta['crqc_year']}**; migration time (Y) = effort size + organisational lead time")
    L.append(f"- Sensitive data detected/declared: **{meta['sensitive']}**; FIPS 140-3 required: **{meta['fips']}**; profile confirmed by user: **{meta['confirmed']}**")
    for a in meta["assumptions"]:
        L.append(f"- {a}")
    if delta:
        L.append("\n### Change since previous scan\n")
        L.append(delta)
    L.append("\n## 2. Prerequisites for PQC readiness\n")
    L.append(md_table(["Prerequisite", "Status", "Detail"], [[p["title"], p.get("status", ""), p.get("detail", "")] for p in prereqs]))
    L.append("\n## 3. Migration roadmap\n")
    for ph in triage.get("roadmap") or []:
        L.append(f"### Phase {ph.get('phase')}: {ph.get('name', '')} ({ph.get('window', '')})\n")
        if ph.get("goal"):
            L.append(ph["goal"] + "\n")
        L.append(md_table(["Item", "Assets", "Effort", "Blocker", "Owner", "Done when"],
                          [[i.get("title"), ", ".join(i.get("assets", [])[:4]), i.get("effort", ""), i.get("blocker", ""),
                            i.get("owner", ""), i.get("acceptance", "")] for i in ph.get("items", [])]))
        L.append("")
    if not triage.get("roadmap"):
        L.append("_No roadmap recorded in triage.json; Claude should add one._\n")
    L.append("\n## 4. Findings\n")
    for sev in SEV_ORDER[:-1]:
        rs = [r for r in rows if r["severity"] == sev]
        if not rs:
            continue
        L.append(f"### {sev} ({len(rs)})\n")
        L.append(md_table(["Asset", "Status", "Where", "Usage / why it matters", "Target", "Deadline", "Mosca margin", "Effort", "Owner"],
                          [[r["name"], r["quantum_status"], loc(r), r.get("usage") or "; ".join(r["why"]) or r["function"], r["target"],
                            f"{r['deadline']['year']} ({r['deadline']['regime']})" if r["deadline"] else "",
                            f"{r['mosca']['margin']:+}y" + ((" HNDL" if r["function"] == "confidentiality" else " trust outlives CRQC") if r["mosca"]["exposed"] else ""), r["effort"], " ".join(r["owners"])] for r in rs]))
        L.append("")
    safe = [r for r in rows if r["severity"] == "Info"]
    if safe:
        L.append(f"### Already quantum-safe ({len(safe)})\n")
        L.append("\n".join(f"- {r['name']} ({loc(r, 2)})" for r in safe) + "\n")
    if triage.get("diffs"):
        L.append("\n## 5. Proposed changes\n")
        for d in triage["diffs"]:
            L.append(f"### {d.get('title')}\n")
            if d.get("rationale"):
                L.append(d["rationale"] + "\n")
            if d.get("interop_risk"):
                L.append(f"**Interop / rollout risk:** {d['interop_risk']}\n")
            L.append(f"```diff\n{d.get('diff', '').rstrip()}\n```\n")
    if triage.get("vendor_asks"):
        L.append("\n## 6. Vendor & third-party asks\n")
        L.append(md_table(["Vendor / service", "Dependency", "Question to ask", "Assets"],
                          [[v.get("vendor"), v.get("dependency"), v.get("question"), ", ".join(v.get("assets", []))] for v in triage["vendor_asks"]]))
    L.append("\n## 7. Method, coverage & limitations\n")
    L.append(f"- Deterministic scan: {scan['scanner']['rules']} rules (code across Java/Kotlin, Go, Rust, Python, JS/TS, C/C++, .NET; "
             f"TLS/SSH/IPsec configs; IaC/KMS; certificates/keys; dependencies & runtimes), then analyst triage.")
    L.append(f"- Languages seen: {', '.join(f'{k} ({v})' for k, v in scan['stats']['languages'].items()) or 'n/a'}; skipped files: {scan['stats']['skipped']}.")
    L.append(f"- Dismissed as false positives: {len(meta['dismissed'])}.")
    L.append("- Static analysis cannot see runtime-negotiated algorithms, external endpoints, or HSM/KMS internals; validate with a live TLS scan (e.g. `openssl s_client -groups X25519MLKEM768`) and vendor confirmations.")
    L.append("- CBOM: `cbom.cdx.json` (CycloneDX 1.6). SARIF: `findings.sarif`. Issue drafts: `issues/`.")
    return "\n".join(L) + "\n"


def md_inline(s):
    s = html.escape(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])_([^_]+)_(?!\w)", r"<em>\1</em>", s)
    return s


def md2html(md):
    """Small markdown subset -> HTML (headings, tables, lists, code fences, paragraphs)."""
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            lang = re.sub(r"[^\w-]", "", ln[3:])  # goes into a class attribute
            buf = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                buf.append(lines[i]); i += 1
            body = "\n".join(f'<span class="{"add" if b.startswith("+") and not b.startswith("+++") else "del" if b.startswith("-") and not b.startswith("---") else ""}">{html.escape(b)}</span>' for b in buf) if lang == "diff" else html.escape("\n".join(buf))
            out.append(f'<pre class="code {lang}">{body}</pre>')
        elif ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|(-+\|)+", lines[i + 1].replace(" ", "")):
            head = [c.strip() for c in ln.strip("|").split(" | ")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in re.split(r"(?<!\\) \| ", lines[i].strip()[1:-1].strip())]); i += 1
            i -= 1
            th = "".join(f"<th>{md_inline(h)}</th>" for h in head)
            trs = "".join("<tr>" + "".join(f'<td class="{"sev-" + c.lower() if c in SEV_ORDER else ""}">{md_inline(c.replace(chr(92) + "|", "|"))}</td>' for c in r) + "</tr>" for r in rows)
            out.append(f'<div class="tw"><table class="filterable"><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>')
        elif re.match(r"^#{1,4} ", ln):
            n = len(ln.split(" ")[0])
            t = ln[n + 1:]
            out.append(f'<h{n} id="{re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")}">{md_inline(t)}</h{n}>')
        elif ln.startswith("- "):
            buf = []
            while i < len(lines) and lines[i].startswith("- "):
                buf.append(f"<li>{md_inline(lines[i][2:])}</li>"); i += 1
            i -= 1
            out.append("<ul>" + "".join(buf) + "</ul>")
        elif ln.strip():
            out.append(f"<p>{md_inline(ln)}</p>")
        i += 1
    return "\n".join(out)


CSS = """
:root{--bg:#fbfbfa;--fg:#1d1d1b;--muted:#6b6b66;--card:#fff;--line:#e6e4df;--crit:#b42318;--high:#c4320a;--med:#b54708;--low:#475467;--info:#067647;--accent:#3e4784;--add:#e7f6ec;--del:#fdecea}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#141413;--fg:#ecebe6;--muted:#a3a29c;--card:#1d1d1b;--line:#33322f;--crit:#f97066;--high:#fd853a;--med:#fdb022;--low:#98a2b3;--info:#47cd89;--accent:#a4bcfd;--add:#0d2b1a;--del:#3a1513}}
:root[data-theme="dark"]{--bg:#141413;--fg:#ecebe6;--muted:#a3a29c;--card:#1d1d1b;--line:#33322f;--crit:#f97066;--high:#fd853a;--med:#fdb022;--low:#98a2b3;--info:#47cd89;--accent:#a4bcfd;--add:#0d2b1a;--del:#3a1513}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1180px;margin:0 auto;padding:24px 16px 64px}h1{font-size:28px;margin:8px 0 4px}h2{margin-top:40px;border-bottom:1px solid var(--line);padding-bottom:6px}
h3{margin-top:28px}code{font:13px ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--line);padding:1px 4px;border-radius:4px}
.tw{overflow-x:auto;border:1px solid var(--line);border-radius:10px;background:var(--card)}table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}th{background:var(--bg);position:sticky;top:0}
td.sev-critical{color:var(--crit);font-weight:600}td.sev-high{color:var(--high);font-weight:600}td.sev-medium{color:var(--med)}td.sev-low{color:var(--low)}td.sev-info{color:var(--info)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:18px 0}.kpi{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}
.kpi b{display:block;font-size:26px}.kpi span{color:var(--muted);font-size:12.5px}.bar{display:flex;height:12px;border-radius:6px;overflow:hidden;margin:6px 0 18px;background:var(--line)}
.bar i{display:block}pre.code{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px;overflow-x:auto;font:12.5px/1.5 ui-monospace,Menlo,monospace}
pre .add{background:var(--add);display:block}pre .del{background:var(--del);display:block}.filter{margin:8px 0 12px;padding:8px 10px;width:100%;max-width:420px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--fg)}
.meta{color:var(--muted)}
"""

JS = """
document.querySelectorAll('h2').forEach(h=>{if(/Findings/.test(h.textContent)){const i=document.createElement('input');i.className='filter';i.placeholder='Filter findings (file, algorithm, owner)…';h.after(i);
i.addEventListener('input',()=>{const q=i.value.toLowerCase();document.querySelectorAll('table.filterable tbody tr').forEach(tr=>{tr.style.display=tr.textContent.toLowerCase().includes(q)?'':'none'})})}});
"""


def build_html(md, rows, title):
    c = counts(rows)
    total = sum(c.values()) or 1
    colors = {"Critical": "var(--crit)", "High": "var(--high)", "Medium": "var(--med)", "Low": "var(--low)", "Info": "var(--info)"}
    bar = "".join(f'<i style="width:{100 * v / total:.1f}%;background:{colors[k]}" title="{k}: {v}"></i>' for k, v in c.items() if v)
    kpis = "".join(f'<div class="kpi"><b style="color:{colors[k]}">{v}</b><span>{k}</span></div>' for k, v in c.items())
    kpis += f'<div class="kpi"><b>{posture(rows)}</b><span>PQC readiness /100</span></div>'
    kpis += f'<div class="kpi"><b>{hndl(rows)}</b><span>HNDL-exposed assets</span></div>'
    body = md2html(md)
    body = body.replace("</h1>", f'</h1><div class="kpis">{kpis}</div><div class="bar">{bar}</div>', 1)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body><main>{body}</main><script>{JS}</script></body></html>")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "item").lower()).strip("-")[:60]


def write_issues(outdir, triage, rows):
    d = os.path.join(outdir, "issues")
    os.makedirs(d, exist_ok=True)
    by_id = {r["id"]: r for r in rows}
    n = 0
    items = [(ph, it) for ph in triage.get("roadmap") or [] for it in ph.get("items", [])]
    if not items:  # fall back to one issue per Critical/High asset
        items = [(dict(phase="?", name="Unplanned"), dict(title=f"Migrate {r['name']}", assets=[r["id"]], effort=r["effort"])) for r in rows if r["severity"] in ("Critical", "High")]
    for ph, it in items:
        n += 1
        assets = [by_id[a] for a in it.get("assets", []) if a in by_id]
        lines = [f"# [PQC] {it.get('title')}", "",
                 f"**Phase {ph.get('phase')}: {ph.get('name', '')}** · effort **{it.get('effort', '?')}** · blocker: {it.get('blocker', 'none')}",
                 f"Labels: `pqc`, `crypto`, `phase-{ph.get('phase')}`" + (f", `{assets[0]['severity'].lower()}`" if assets else ""), ""]
        if it.get("detail_md"):
            lines += [it["detail_md"], ""]
        if assets:
            lines += ["## Affected assets", ""] + [f"- **{a['name']}** ({a['severity']}, {a['quantum_status']}) → {a['target']}" +
                                                    (f"; deadline {a['deadline']['year']} ({a['deadline']['regime']})" if a["deadline"] else "") + "\n  " +
                                                    ", ".join(f"`{f['file']}:{f['line']}`" for f in a["occurrences"][:8]) for a in assets] + [""]
        if it.get("acceptance"):
            lines += ["## Done when", "", it["acceptance"], ""]
        owners = it.get("owner") or " ".join(sorted({o for a in assets for o in a["owners"]}))
        if owners:
            lines += [f"Suggested owner(s): {owners}", ""]
        lines += ["_Drafted by crypto-review. Not filed automatically._"]
        with open(os.path.join(d, f"{n:02d}-{slug(it.get('title'))}.md"), "w") as fh:
            fh.write("\n".join(lines) + "\n")
    return n


def delta_md(prev_path, cur_cbom):
    prev = load(prev_path)
    def idx(b):
        return {c["bom-ref"]: {p["name"]: p["value"] for p in c.get("properties", [])} | {"name": c.get("name")} for c in b.get("components", []) if "bom-ref" in c}
    p, c = idx(prev), idx(cur_cbom)
    added = [k for k in c if k not in p and c[k].get("crypto-review:severity") not in (None, "Info")]
    removed = [k for k in p if k not in c and p[k].get("crypto-review:severity") not in (None, "Info")]
    changed = [k for k in c if k in p and c[k].get("crypto-review:severity") != p[k].get("crypto-review:severity")]
    rows = [["Added (new risk)", len(added), ", ".join(c[k]["name"] for k in added[:8])],
            ["Remediated / removed", len(removed), ", ".join(p[k]["name"] for k in removed[:8])],
            ["Severity changed", len(changed), ", ".join(f"{c[k]['name']} ({p[k].get('crypto-review:severity')}→{c[k].get('crypto-review:severity')})" for k in changed[:8])]]
    return f"Compared with `{os.path.basename(prev_path)}` ({prev.get('metadata', {}).get('timestamp', '?')}):\n\n" + md_table(["Change", "Count", "Examples"], rows) + "\n"


def unknown_ids(scan, triage):
    """triage.json entries that point at nothing in scan.json: typos, or code that changed since the triage was written."""
    fids, aids = {f["id"] for f in scan["findings"]}, {a["id"] for a in scan["assets"]}
    bad = [f"dismiss: {k}" for k in triage.get("dismiss") or {} if k not in fids]
    bad += [f"asset_overrides: {k}" for k in triage.get("asset_overrides") or {} if k not in aids]
    for ph in triage.get("roadmap") or []:
        bad += [f"roadmap '{it.get('title')}': {a}" for it in ph.get("items") or [] for a in it.get("assets") or [] if a not in aids]
    bad += [f"diffs '{d.get('title')}': {d['asset']}" for d in triage.get("diffs") or [] if d.get("asset") and d["asset"] not in aids]
    bad += [f"vendor_asks '{v.get('vendor')}': {a}" for v in triage.get("vendor_asks") or [] for a in v.get("assets") or [] if a not in aids]
    return bad


def render(args):
    scan = load(args.scan)
    triage = load(args.triage) if args.triage else {}
    bad = unknown_ids(scan, triage)
    if bad:
        print(f"WARNING: {len(bad)} triage.json reference(s) match nothing in scan.json (typo, or the code changed):\n  "
              + "\n  ".join(bad[:40]), file=sys.stderr)
    rows, meta = assess(scan, triage)
    os.makedirs(args.out, exist_ok=True)
    bom = cbom(scan, rows, meta)
    delta = delta_md(args.previous, bom) if args.previous else None
    prereqs = auto_prereqs(scan, rows)
    seen = {p["title"] for p in prereqs}
    prereqs = [p for p in (triage.get("prerequisites") or [])] + [p for p in prereqs if p["title"] not in {q.get("title") for q in triage.get("prerequisites") or []}]
    md = build_report_md(scan, rows, meta, triage, prereqs, delta)
    name = (scan["repo"].get("remote") or scan["repo"].get("path") or "").rstrip("/").split("/")[-1].removesuffix(".git")
    files = {"cbom.cdx.json": json.dumps(bom, indent=2), "findings.sarif": json.dumps(sarif(scan, rows), indent=2),
             "report.md": md, "report.html": build_html(md, rows, f"PQC Review: {name}")}
    if delta:
        files["delta.md"] = delta
    for fn, content in files.items():
        with open(os.path.join(args.out, fn), "w") as fh:
            fh.write(content)
    n_issues = write_issues(args.out, triage, rows)
    summary = dict(repo=name, remote=scan["repo"].get("remote"), commit=scan["repo"].get("commit"), scanned_at=scan["scanned_at"],
                   counts=counts(rows), readiness=posture(rows), hndl_exposed=hndl(rows),
                   earliest_deadline=min((r["deadline"]["year"] for r in rows if r["deadline"]), default=None),
                   top=[dict(name=r["name"], severity=r["severity"], target=r["target"]) for r in rows[:5]],
                   regimes=meta["regimes"], assets=len(rows))
    with open(os.path.join(args.out, "summary.json"), "w") as fh:
        json.dump(summary, fh, indent=2)
    print(f"wrote {', '.join(files)} + {n_issues} issue drafts + summary.json to {args.out}")
    print(f"severity {summary['counts']} readiness {summary['readiness']}/100 hndl-exposed {summary['hndl_exposed']}")


def portfolio(args):
    rows = []
    for d in args.dirs:
        p = os.path.join(d, "summary.json")
        if os.path.isfile(p):
            s = load(p)
            s["dir"] = d
            rows.append(s)
    rows.sort(key=lambda s: (s["readiness"], -s["counts"]["Critical"], -s["counts"]["High"]))
    md = ["# PQC Portfolio Rollup\n", f"_{len(rows)} repositories · generated {TODAY.isoformat()}_\n",
          "Ranked worst-first (lowest readiness, most Critical/High). Migrate top-down; shared libraries and edge/TLS terminators first.\n",
          md_table(["#", "Repository", "Readiness", "Critical", "High", "Medium", "HNDL-exposed", "Earliest deadline", "Top risk"],
                   [[i + 1, s["repo"], f"{s['readiness']}/100", s["counts"]["Critical"], s["counts"]["High"], s["counts"]["Medium"],
                     s["hndl_exposed"], s["earliest_deadline"] or "", (s["top"][0]["name"] + " → " + s["top"][0]["target"]) if s["top"] else ""] for i, s in enumerate(rows)])]
    agg = {k: sum(s["counts"][k] for s in rows) for k in SEV_ORDER}
    md.append("\n**Totals:** " + ", ".join(f"{k} {v}" for k, v in agg.items()))
    text = "\n".join(md) + "\n"
    os.makedirs(args.out, exist_ok=True)
    open(os.path.join(args.out, "portfolio.md"), "w").write(text)
    open(os.path.join(args.out, "portfolio.html"), "w").write(
        f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>PQC Portfolio</title><style>{CSS}</style></head><body><main>{md2html(text)}</main></body></html>')
    print(f"portfolio of {len(rows)} repos -> {args.out}/portfolio.md, portfolio.html")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render")
    r.add_argument("scan")
    r.add_argument("--triage")
    r.add_argument("--previous", help="previous cbom.cdx.json for delta")
    r.add_argument("--out", required=True)
    p = sub.add_parser("portfolio")
    p.add_argument("dirs", nargs="+")
    p.add_argument("--out", required=True)
    a = ap.parse_args()
    render(a) if a.cmd == "render" else portfolio(a)


if __name__ == "__main__":
    main()
