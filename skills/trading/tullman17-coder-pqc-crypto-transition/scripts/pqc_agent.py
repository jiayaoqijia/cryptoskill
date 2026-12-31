#!/usr/bin/env python3
"""PQC Agent Check, Sync, Plan, Apply & Rollback CLI (stdlib only, Python 3.8+).

Aligned with:
- USG Follow-Up Joint Statement on Post-Quantum Cryptography (Dec 30, 2026)
- NIST Cryptographic Algorithm Transitions / SP 800-131A Rev. 3 (updated Dec 30, 2026)
- NSA Cybersecurity Advisory PP-26-4956: Immediate Actions to Push Toward Post-Quantum (Dec 2026)
- IETF RFC 10024: PQ/T Hybrid Key Agreement Mechanisms for TLS 1.3 (Aug 2026)
"""

import argparse
import base64
import datetime
import json
import os
import platform
import re
import shutil
import ssl
import struct
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

NIST_CATALOG_URL = (
    "https://csrc.nist.gov/csrc/media/Projects/crypto-transitions/data/crypto-status.json"
)
SCRIPT_DIR = Path(__file__).resolve().parent
KIT_DIR = SCRIPT_DIR.parent
DEFAULT_SNAPSHOT_PATH = KIT_DIR / "data" / "nist-crypto-status-snapshot.json"
DEFAULT_CACHE_PATH = Path.home() / ".cache" / "pqc-agent" / "crypto-status.json"

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "INFO": 3, "OK": 4}

# Algorithms mapped to NIST catalog record IDs (dataset schema 0.3.0)
CATALOG_IDS = [
    "dsa",
    "ffdh",
    "ffmqv",
    "ffc-ka-nonconforming",
    "ecdh",
    "ecdsa",
    "eddsa",
    "rsassa-pss",
    "rsassa-pkcs1-v1_5",
    "rsa-oaep",
    "ml-kem",
    "ml-dsa",
    "slh-dsa",
    "lms",
    "hss",
    "xmss",
    "aes",
    "tdea",
    "sha-1",
    "sha-224",
    "sha-256",
    "sha-384",
    "sha-512",
]

# Pairing-based cryptography indicators (CRITICAL immediate mitigation tier)
PAIRING_PATTERNS = [
    (r"@chainsafe/blst", "blst pairing-based BLS12-381 library"),
    (r"\bblst\b", "blst pairing-based BLS12-381 library"),
    (r"\bpy_ecc\b", "py_ecc pairing-based BN128/BLS12-381 library"),
    (r"\bark[-_]bls12[-_]381\b", "ark-bls12-381 pairing-based curve crate"),
    (r"\bark[-_]bn254\b", "ark-bn254 pairing-based curve crate"),
    (r"\bhalo2curves\b", "halo2curves pairing-based curve crate"),
    (r"\bgnark[-_]crypto\b", "gnark-crypto pairing-based library"),
    (r"\blibpbc\b", "libpbc pairing-based cryptography library"),
    (r"\bherumi/mcl\b", "herumi/mcl pairing-based cryptography library"),
    (r"\bmcl[-_]wasm\b", "mcl-wasm pairing-based cryptography library"),
    (r"\bmiracl\b", "MIRACL pairing-based cryptography library"),
    (r"\brelic[-_]toolkit\b|\binclude\s*[<\"].*relic\.h", "RELIC pairing-based library"),
    (r"\b(bls12[-_]381|bn254|alt_bn128|bn128)\b", "Pairing-based elliptic curve (BLS12-381/BN254)"),
]

CRITICAL_SOURCE_PATTERNS = [
    (r"BEGIN " + r"DSA PRIVATE KEY", "DSA private key (disallowed immediately)", "dsa"),
    (r"BEGIN " + r"X9\.42 DH PARAMETERS", "X9.42 / FIPS 186 small-subgroup DH parameters", "ffdh"),
    (r"1\.2\.840\.10046\.2\.1", "OID 1.2.840.10046.2.1 (X9.42 DH parameters)", "ffdh"),
    (r"\b(modp1024s160|modp2048s224|modp2048s256)\b", "Deprecated IKEv2 Group 22/23/24 (FIPS 186 DH)", "ffdh"),
    (r"\bDSA\.generate\b|\bdsa\.generate_private_key\b", "DSA key generation call", "dsa"),
]

HIGH_SOURCE_PATTERNS = [
    (r'["\']ES256K?["\']', "JOSE/JWT ES256/ES256K (<384-bit ECC)", "ecdsa"),
    (r'["\']EdDSA["\']', "JOSE/JWT EdDSA (likely Ed25519; verify curve)", "eddsa"),
    (r"\bSECP256R1\b|\bSECP256K1\b|\bprime256v1\b", "Deprecated <384-bit prime-field curve (P-256/secp256k1)", "ecdsa"),
    (r"\belliptic\.P256\(\)", "Go elliptic.P256() (<384-bit ECC)", "ecdh"),
    (r"\bcrypto/ed25519\b", "Go crypto/ed25519 (deprecated standalone)", "eddsa"),
]

SKIP_DIRS = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    "target",
    ".tox",
    "dist",
    "build",
}

MANIFEST_FILES = {
    "package.json",
    "Cargo.toml",
    "go.mod",
    "requirements.txt",
    "pyproject.toml",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
}

SOURCE_EXTS = {
    ".py",
    ".js",
    ".ts",
    ".mjs",
    ".cjs",
    ".go",
    ".rs",
    ".java",
    ".kt",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
    ".yml",
    ".yaml",
    ".toml",
    ".json",
    ".cfg",
    ".conf",
    ".ini",
    ".pem",
}

IKE_WEAK_GROUPS = {
    "modp1024s160": "IKEv2 Group 22 (1024-bit MODP w/ 160-bit subgroup)",
    "modp2048s224": "IKEv2 Group 23 (2048-bit MODP w/ 224-bit subgroup)",
    "modp2048s256": "IKEv2 Group 24 (2048-bit MODP w/ 256-bit subgroup)",
    "dh22": "IKEv2 Group 22 (FIPS 186 small-subgroup DH)",
    "dh23": "IKEv2 Group 23 (FIPS 186 small-subgroup DH)",
    "dh24": "IKEv2 Group 24 (FIPS 186 small-subgroup DH)",
    "modp768": "768-bit MODP Group 1 (disallowed)",
    "modp1024": "1024-bit MODP Group 2 (disallowed)",
    "modp1536": "1536-bit MODP Group 5 (disallowed)",
    "dh1": "Group 1 (768-bit MODP, disallowed)",
    "dh2": "Group 2 (1024-bit MODP, disallowed)",
    "dh5": "Group 5 (1536-bit MODP, disallowed)",
}

SSH_CRITICAL_KEX = {
    "diffie-hellman-group1-sha1",
    "diffie-hellman-group14-sha1",
    "diffie-hellman-group-exchange-sha1",
}

SSH_PQ_NIST_KEX = {"mlkem768x25519-sha256"}
SSH_PQ_INTERIM_KEX = {
    "sntrup761x25519-sha512@openssh.com",
    "sntrup761x25519-sha512",
}

TLS_HYBRID_GROUPS = {
    "x25519mlkem768",
    "secp256r1mlkem768",
    "secp384r1mlkem1024",
    "mlkem512",
    "mlkem768",
    "mlkem1024",
}


def utc_now_str() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def utc_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def run_cmd(
    cmd: List[str], timeout: int = 15, env: Optional[Dict[str, str]] = None
) -> Tuple[int, str, str]:
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            env=env,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except FileNotFoundError:
        return 127, "", f"command not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, "", f"command timed out: {' '.join(cmd)}"
    except Exception as exc:
        return 1, "", str(exc)


def parse_version_tuple(text: str) -> Tuple[int, int, int]:
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    if not m:
        return (0, 0, 0)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3) or 0))


def is_virtual_root(root: Path) -> bool:
    return root.resolve() != Path("/").resolve()


def resolve_under_root(root: Path, rel_abs: str) -> Path:
    return root / rel_abs.lstrip("/")


def default_state_dir(root: Path) -> Path:
    if is_virtual_root(root):
        return root / "var" / "lib" / "pqc-agent"
    if os.geteuid() == 0:
        return Path("/var/lib/pqc-agent")
    return Path.home() / ".local" / "state" / "pqc-agent"


def is_dir_writable_or_creatable(path: Path) -> bool:
    cur = path
    while not cur.exists():
        parent = cur.parent
        if parent == cur:
            return False
        cur = parent
    return cur.is_dir() and os.access(str(cur), os.W_OK | os.X_OK)


class NistCatalog:
    """Loads and queries NIST crypto-status.json (schema 0.3.0)."""

    def __init__(self, data: Dict[str, Any], source_path: Path):
        self.data = data
        self.source_path = source_path
        self.schema_version = data.get("schema_version", "unknown")
        self.dataset_version = (data.get("dataset") or {}).get("version", "unknown")
        self.build_mode = (data.get("dataset") or {}).get("build_mode", "unknown")
        self.records: Dict[str, Dict[str, Any]] = {
            r["id"]: r for r in data.get("records", []) if isinstance(r, dict) and "id" in r
        }

    @classmethod
    def load(cls, catalog_path: Optional[Path] = None) -> "NistCatalog":
        candidates: List[Path] = []
        if catalog_path:
            candidates.append(catalog_path)
        if DEFAULT_CACHE_PATH.exists():
            candidates.append(DEFAULT_CACHE_PATH)
        candidates.append(DEFAULT_SNAPSHOT_PATH)

        for cand in candidates:
            if cand and cand.is_file():
                with open(cand, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                return cls(data, cand)
        return cls({"schema_version": "0.0.0", "dataset": {"version": "missing"}, "records": []}, DEFAULT_SNAPSHOT_PATH)

    def summarize_record(self, record_id: str) -> Dict[str, Any]:
        rec = self.records.get(record_id)
        if not rec:
            return {"id": record_id, "found": False}
        ids = rec.get("identifiers") or {}
        cdx = []
        if isinstance(ids, dict):
            for item in ids.get("cyclonedx", []) or []:
                if isinstance(item, dict) and item.get("name"):
                    cdx.append(item["name"])
                elif isinstance(item, str):
                    cdx.append(item)
        timelines = []
        for entry in rec.get("status", []) or []:
            timelines.append(
                {
                    "uses": entry.get("uses"),
                    "parameters": entry.get("parameters"),
                    "timeline": entry.get("timeline"),
                }
            )
        return {
            "id": record_id,
            "found": True,
            "name": rec.get("name"),
            "family": rec.get("family"),
            "function": rec.get("function"),
            "quantum_vulnerable": rec.get("quantum_vulnerable"),
            "cyclonedx_names": sorted(set(cdx))[:6],
            "timelines": timelines,
            "citation": "SP 800-131A Rev. 3 / csrc.nist.gov/projects/crypto-transitions",
        }

    def status_brief(self, record_id: str) -> str:
        rec = self.records.get(record_id)
        if not rec:
            return f"NIST:{record_id} (not in local catalog)"
        statuses = rec.get("status") or []
        primary = [
            e
            for e in statuses
            if any(u in ("sign", "ke-initiate", "key-establish", "encrypt") for u in (e.get("uses") or []))
        ]
        chosen = (primary or statuses)[:4]
        parts = []
        for entry in chosen:
            uses = ",".join(entry.get("uses") or [])
            params = entry.get("parameters") or {}
            p_bits = []
            for pk, pv in params.items():
                if isinstance(pv, list):
                    p_bits.append(f"{pk}={','.join(str(x) for x in pv)}")
                else:
                    p_bits.append(f"{pk}={pv}")
            p_str = f"({'; '.join(p_bits)}) " if p_bits else ""
            tl = entry.get("timeline") or []
            tl_str = " -> ".join(
                (
                    "%s(%s)"
                    % (
                        t.get("status", "?"),
                        t.get("from") or ("until " + t["until"] if t.get("until") else "now"),
                    )
                )
                for t in tl
            )
            parts.append(f"{p_str}{uses}: {tl_str}")
        return f"NIST:{record_id} [{'; '.join(parts)}]"

    def diff_statuses(self, other: "NistCatalog") -> List[str]:
        changes: List[str] = []
        all_ids = sorted(set(self.records.keys()) | set(other.records.keys()))
        for rid in all_ids:
            old_r = self.records.get(rid)
            new_r = other.records.get(rid)
            if not old_r:
                changes.append(f"+ NEW record: {rid} ({new_r.get('name')})")
            elif not new_r:
                changes.append(f"- REMOVED record: {rid}")
            else:
                old_s = json.dumps(
                    [(e.get("uses"), e.get("parameters"), e.get("timeline")) for e in old_r.get("status", [])],
                    sort_keys=True,
                )
                new_s = json.dumps(
                    [(e.get("uses"), e.get("parameters"), e.get("timeline")) for e in new_r.get("status", [])],
                    sort_keys=True,
                )
                if old_s != new_s:
                    changes.append(f"~ STATUS CHANGED: {rid} ({new_r.get('name')})")
        return changes


def fetch_nist_catalog() -> Dict[str, Any]:
    """Fetch NIST crypto-status.json using curl first (avoids Python-urllib HTTP 403)."""
    if shutil.which("curl"):
        rc, out, err = run_cmd(
            ["curl", "-fsSL", "--max-time", "20", "-H", "Accept: application/json", NIST_CATALOG_URL],
            timeout=25,
        )
        if rc == 0 and out.strip():
            return json.loads(out)
        curl_err = err.strip() or f"exit {rc}"
    else:
        curl_err = "curl not installed"

    req = urllib.request.Request(
        NIST_CATALOG_URL,
        headers={
            "User-Agent": "pqc-agent-kit/1.0 (https://csrc.nist.gov/projects/crypto-transitions)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(f"Failed to fetch NIST catalog (curl: {curl_err}; urllib: {exc})")


def cmd_sync_nist(args: argparse.Namespace) -> int:
    local = NistCatalog.load(Path(args.catalog_path) if args.catalog_path else None)
    print(f"[sync-nist] Fetching {NIST_CATALOG_URL} ...")
    try:
        remote_data = fetch_nist_catalog()
    except Exception as exc:
        print(f"[sync-nist] ERROR: {exc}", file=sys.stderr)
        return 1

    if not isinstance(remote_data, dict) or "records" not in remote_data:
        print("[sync-nist] ERROR: Unexpected payload format (missing 'records').", file=sys.stderr)
        return 1

    remote = NistCatalog(remote_data, Path(NIST_CATALOG_URL))
    diffs = local.diff_statuses(remote)

    target_path = Path(args.catalog_path) if args.catalog_path else DEFAULT_CACHE_PATH
    if not is_dir_writable_or_creatable(target_path.parent) or (
        target_path.exists() and not os.access(str(target_path), os.W_OK)
    ):
        target_path = DEFAULT_SNAPSHOT_PATH

    target_path.parent.mkdir(parents=True, exist_ok=True)
    with open(target_path, "w", encoding="utf-8") as fh:
        json.dump(remote_data, fh, indent=2)
        fh.write("\n")

    print(
        f"[sync-nist] Synced OK -> {target_path}\n"
        f"  schema_version : {remote.schema_version}\n"
        f"  dataset.version: {remote.dataset_version} (was {local.dataset_version})\n"
        f"  records        : {len(remote.records)} (was {len(local.records)})\n"
        f"  status changes : {len(diffs)}"
    )
    for line in diffs[:25]:
        print(f"    {line}")
    if len(diffs) > 25:
        print(f"    ... and {len(diffs) - 25} more changes")
    return 0


class Auditor:
    def __init__(
        self,
        root: Path,
        profile: str,
        catalog: NistCatalog,
        scan_dirs: List[Path],
        probe_targets: List[str],
    ):
        self.root = root
        self.virtual = is_virtual_root(root)
        self.profile = profile
        self.catalog = catalog
        self.scan_dirs = scan_dirs
        self.probe_targets = probe_targets
        self.findings: List[Dict[str, Any]] = []
        self.cbom: List[Dict[str, Any]] = []
        self.actions: List[Dict[str, Any]] = []
        self.meta: Dict[str, Any] = {
            "timestamp": utc_iso(),
            "root": str(root),
            "profile": profile,
            "nist_catalog": {
                "path": str(catalog.source_path),
                "schema_version": catalog.schema_version,
                "dataset_version": catalog.dataset_version,
                "record_count": len(catalog.records),
            },
        }
        self._id_counter = 0

    def add_finding(
        self,
        severity: str,
        category: str,
        title: str,
        detail: str,
        remediation: str,
        target: str = "",
        nist_id: Optional[str] = None,
        nsa_action: Optional[int] = None,
    ) -> None:
        self._id_counter += 1
        rec = {
            "id": f"PQC-{self._id_counter:04d}",
            "severity": severity,
            "category": category,
            "title": title,
            "detail": detail,
            "target": target,
            "remediation": remediation,
            "nist_id": nist_id,
            "nist_status": self.catalog.status_brief(nist_id) if nist_id else None,
            "nsa_action": nsa_action,
        }
        self.findings.append(rec)

    def add_cbom_component(
        self,
        name: str,
        asset_type: str,
        algorithm: str,
        location: str,
        nist_id: Optional[str] = None,
        quantum_safe: bool = False,
        notes: str = "",
    ) -> None:
        self.cbom.append(
            {
                "type": "cryptographic-asset",
                "name": name,
                "bom-ref": f"crypto:{len(self.cbom) + 1}",
                "cryptoProperties": {
                    "assetType": asset_type,
                    "algorithmProperties": {
                        "primitive": algorithm,
                        "nistCatalogId": nist_id,
                        "quantumResistant": quantum_safe,
                    },
                },
                "location": location,
                "notes": notes,
            }
        )

    def add_action(self, phase: str, summary: str, command: str = "", automated: bool = False) -> None:
        self.actions.append(
            {
                "phase": phase,
                "summary": summary,
                "command": command,
                "automated_by_apply": automated,
            }
        )

    def run_all(self) -> None:
        self.audit_os_and_crypto_policy()
        self.audit_openssl()
        self.audit_openssh()
        self.audit_tls_and_proxies()
        self.audit_x509_certificates()
        self.audit_vpn_ipsec_wireguard()
        if not self.virtual:
            self.audit_language_runtimes()
        if self.scan_dirs:
            self.audit_workspace_cbom()

    def audit_os_and_crypto_policy(self) -> None:
        os_release = resolve_under_root(self.root, "/etc/os-release")
        os_info: Dict[str, str] = {}
        if os_release.is_file():
            for line in os_release.read_text(encoding="utf-8", errors="ignore").splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    os_info[k.strip()] = v.strip().strip('"')
        pretty = os_info.get("PRETTY_NAME", "Unknown OS")
        os_id = os_info.get("ID", "").lower()
        ver_id = os_info.get("VERSION_ID", "")
        self.meta["os"] = {"pretty_name": pretty, "id": os_id, "version_id": ver_id}
        if not self.virtual:
            self.meta["os"]["kernel"] = platform.release()

        fips_path = resolve_under_root(self.root, "/proc/sys/crypto/fips_enabled")
        fips_enabled = False
        if fips_path.is_file():
            fips_enabled = fips_path.read_text(encoding="utf-8", errors="ignore").strip() == "1"
        self.meta["os"]["fips_enabled"] = fips_enabled
        if fips_enabled:
            self.add_finding(
                "INFO",
                "OS/Policy",
                "FIPS mode is enabled",
                "Kernel FIPS flag is 1; confirm validated CMVP modules support ML-KEM/ML-DSA or approved hybrids.",
                "Align with revised FIPS 140 IG Annex C.A / SP 800-131A Rev. 3 hybrid rules.",
                target=str(fips_path),
                nsa_action=5,
            )

        crypto_pol = resolve_under_root(self.root, "/etc/crypto-policies/config")
        if crypto_pol.is_file():
            pol_text = crypto_pol.read_text(encoding="utf-8", errors="ignore").strip()
            self.meta["os"]["crypto_policy"] = pol_text
            if ":PQ" in pol_text or (os_id in ("rhel", "rocky", "almalinux") and parse_version_tuple(ver_id) >= (10, 1, 0)):
                self.add_finding(
                    "OK",
                    "OS/Policy",
                    f"System crypto-policy includes PQC ({pol_text})",
                    "System-wide policy enables/prefers post-quantum cryptography.",
                    "None required; verify services do not override policy with pinned lists.",
                    target=str(crypto_pol),
                    nsa_action=5,
                )
            else:
                self.add_finding(
                    "HIGH",
                    "OS/Policy",
                    f"System crypto-policy lacks :PQ subpolicy ({pol_text})",
                    "RHEL/Fedora policy does not explicitly enable post-quantum defaults.",
                    "Run `sudo update-crypto-policies --set DEFAULT:PQ` (RHEL 9.7+/10+) and reboot/restart services.",
                    target=str(crypto_pol),
                    nsa_action=5,
                )
                self.add_action(
                    "Phase 3",
                    "Enable system PQC crypto-policy",
                    "sudo update-crypto-policies --set DEFAULT:PQ",
                    automated=True,
                )

        if os_id == "ubuntu" and ver_id.startswith("24.04"):
            self.add_finding(
                "INFO",
                "OS/Policy",
                "Ubuntu 24.04 LTS baseline gap detected",
                "Stock Ubuntu 24.04 ships OpenSSL 3.0.x (no ML-KEM/ML-DSA) and OpenSSH 9.6p1 (sntrup761 only, no mlkem768x25519-sha256). Ubuntu 26.04 LTS ships OpenSSL 3.5 + OpenSSH 10.2; Canonical opened an Ubuntu 24.04 PQC preview backport in Dec 2026.",
                "Plan upgrade to Ubuntu 26.04 LTS or test Canonical's Ubuntu 24.04 OpenSSL 3.5 PQC preview PPA; track residual gap in POA&M.",
                target=str(os_release),
                nsa_action=5,
            )

        if not self.virtual:
            if shutil.which("apt-cache"):
                rc, out, _ = run_cmd(["apt-cache", "policy", "openssl", "openssh-client", "ca-certificates"])
                if rc == 0:
                    self.meta["os"]["apt_policy_snippet"] = out.strip()[:1200]
            elif shutil.which("dnf"):
                rc, out, _ = run_cmd(["dnf", "-q", "check-update", "openssl", "openssh-clients", "ca-certificates"])
                if rc == 100 and out.strip():
                    self.add_finding(
                        "MEDIUM",
                        "OS/Policy",
                        "Pending crypto package upgrades via dnf",
                        out.strip()[:400],
                        "Re-run with `--apply --apply-packages` or run `dnf upgrade -y openssl openssh-clients ca-certificates`.",
                        nsa_action=5,
                    )
            elif shutil.which("apk"):
                rc, out, _ = run_cmd(["apk", "version", "-l", "<"])
                if rc == 0 and any(p in out for p in ("openssl", "openssh", "ca-certificates")):
                    self.add_finding(
                        "MEDIUM",
                        "OS/Policy",
                        "Pending crypto package upgrades via apk",
                        out.strip()[:400],
                        "Run `apk upgrade openssl openssh ca-certificates`.",
                        nsa_action=5,
                    )

    def _detect_openssl_info(self) -> Dict[str, Any]:
        info: Dict[str, Any] = {
            "installed": False,
            "version_raw": "",
            "version_tuple": (0, 0, 0),
            "pqc_kems": [],
            "pqc_sigs": [],
        }
        if not shutil.which("openssl"):
            return info
        rc, out, err = run_cmd(["openssl", "version"])
        raw = (out or err).strip()
        info["installed"] = rc == 0
        info["version_raw"] = raw
        info["version_tuple"] = parse_version_tuple(raw)

        rc_k, out_k, _ = run_cmd(["openssl", "list", "-kem-algorithms"])
        if rc_k == 0:
            for alg in ("ML-KEM-512", "ML-KEM-768", "ML-KEM-1024"):
                if alg.lower() in out_k.lower():
                    info["pqc_kems"].append(alg)
        rc_s, out_s, _ = run_cmd(["openssl", "list", "-signature-algorithms"])
        if rc_s == 0:
            for alg in ("ML-DSA-44", "ML-DSA-65", "ML-DSA-87", "SLH-DSA"):
                if alg.lower() in out_s.lower():
                    info["pqc_sigs"].append(alg)
        return info

    def audit_openssl(self) -> None:
        if not self.virtual:
            ossl = self._detect_openssl_info()
            self.meta["openssl"] = ossl
            if not ossl["installed"]:
                self.add_finding("INFO", "OpenSSL", "OpenSSL binary not found", "", "Install OpenSSL >= 3.5.0.", nsa_action=5)
            else:
                vt = ossl["version_tuple"]
                if vt >= (3, 5, 0):
                    self.add_finding(
                        "OK",
                        "OpenSSL",
                        f"System OpenSSL supports native PQC ({ossl['version_raw']})",
                        f"KEMs: {ossl['pqc_kems'] or ['check provider']}; Signatures: {ossl['pqc_sigs'] or ['check provider']}",
                        "Ensure services do not override default TLS 1.3 groups with classical-only lists.",
                        target="openssl",
                        nist_id="ml-kem",
                        nsa_action=5,
                    )
                    self.add_cbom_component("System OpenSSL", "library", ossl["version_raw"], "system", "ml-kem", True)
                else:
                    self.add_finding(
                        "HIGH",
                        "OpenSSL",
                        f"System OpenSSL < 3.5.0 lacks native ML-KEM/ML-DSA ({ossl['version_raw']})",
                        "OpenSSL 3.5.0+ (LTS until April 2030) is required for native FIPS 203/204/205 and default TLS 1.3 X25519MLKEM768.",
                        "Upgrade OS/OpenSSL to >= 3.5.0 (or deploy PQC-native LTS backport); use P-384/P-521 interim classical config until upgraded.",
                        target="openssl",
                        nist_id="ecdh",
                        nsa_action=5,
                    )
                    self.add_cbom_component("System OpenSSL", "library", ossl["version_raw"], "system", "ecdh", False)
                    self.add_action(
                        "Phase 3",
                        "Upgrade system OpenSSL to >= 3.5.0 (native ML-KEM/ML-DSA/SLH-DSA & X25519MLKEM768)",
                        "apt-get update && apt-get install --only-upgrade openssl libssl3t64 ca-certificates curl  # or upgrade to Ubuntu 26.04 / RHEL 10.1",
                        automated=True,
                    )

        cnf_candidates = [resolve_under_root(self.root, "/etc/ssl/openssl.cnf")]
        cnf_dir = resolve_under_root(self.root, "/etc/ssl/openssl.cnf.d")
        if cnf_dir.is_dir():
            cnf_candidates.extend(sorted(cnf_dir.glob("*.cnf")))

        for cnf in cnf_candidates:
            if not cnf.is_file():
                continue
            text = cnf.read_text(encoding="utf-8", errors="ignore")
            for lineno, line in enumerate(text.splitlines(), 1):
                stripped = line.split("#", 1)[0].strip()
                if not stripped:
                    continue
                m_proto = re.match(r"^MinProtocol\s*=\s*(.+)$", stripped, re.I)
                if m_proto:
                    proto = m_proto.group(1).strip()
                    if proto.lower() in ("sslv3", "tlsv1", "tlsv1.0", "tlsv1.1"):
                        self.add_finding(
                            "CRITICAL",
                            "OpenSSL",
                            f"Insecure MinProtocol in openssl.cnf ({proto})",
                            f"{cnf}:{lineno} permits deprecated TLS < 1.2.",
                            "Set `MinProtocol = TLSv1.3` (or `TLSv1.2` minimum for interim compatibility).",
                            target=f"{cnf}:{lineno}",
                            nsa_action=2,
                        )
                m_grp = re.match(r"^(Groups|Curves)\s*=\s*(.+)$", stripped, re.I)
                if m_grp:
                    val = m_grp.group(2).strip()
                    tokens = [t.strip().lower() for t in re.split(r"[:,\s]+", val) if t.strip()]
                    has_hybrid = any(t in TLS_HYBRID_GROUPS for t in tokens)
                    has_weak_ec = any(t in ("prime256v1", "secp256r1", "p-256", "p-224", "secp224r1", "x25519") for t in tokens)
                    if not has_hybrid and has_weak_ec:
                        self.add_finding(
                            "HIGH",
                            "OpenSSL",
                            f"Hardcoded {m_grp.group(1)} pins classical <384-bit curves without ML-KEM hybrid",
                            f"{cnf}:{lineno}: `{val}` overrides OpenSSL 3.5+ PQC defaults.",
                            "Use `X25519MLKEM768:SecP384r1MLKEM1024:secp384r1:secp521r1` (OpenSSL 3.5+) or `secp384r1:secp521r1` interim.",
                            target=f"{cnf}:{lineno}",
                            nist_id="ecdh",
                            nsa_action=2,
                        )
                if "legacy_sect" in stripped and "activate" in stripped:
                    self.add_finding(
                        "INFO",
                        "OpenSSL",
                        "OpenSSL legacy provider reference detected",
                        f"{cnf}:{lineno}: Check that legacy provider is commented out unless required for legacy-use decryption.",
                        "Keep legacy provider disabled for new protection.",
                        target=f"{cnf}:{lineno}",
                    )

    def _query_openssh_capabilities(self) -> Dict[str, Any]:
        caps: Dict[str, Any] = {"version_raw": "", "version_tuple": (0, 0, 0), "kex": [], "key": []}
        if not shutil.which("ssh"):
            return caps
        _, out_v, err_v = run_cmd(["ssh", "-V"])
        ver = (err_v or out_v).strip()
        caps["version_raw"] = ver
        caps["version_tuple"] = parse_version_tuple(ver)
        rc_k, out_k, _ = run_cmd(["ssh", "-Q", "kex"])
        if rc_k == 0:
            caps["kex"] = [l.strip() for l in out_k.splitlines() if l.strip()]
        rc_t, out_t, _ = run_cmd(["ssh", "-Q", "key"])
        if rc_t == 0:
            caps["key"] = [l.strip() for l in out_t.splitlines() if l.strip()]
        return caps

    def _parse_ssh_pubkey_info(self, line: str) -> Optional[Tuple[str, int, str]]:
        """Return (key_type, bit_len, comment) from an OpenSSH public key line."""
        line = line.strip()
        if not line or line.startswith("#"):
            return None
        parts = line.split()
        # Handle authorized_keys options prefix
        idx = 0
        while idx < len(parts) and not (
            parts[idx].startswith(("ssh-", "ecdsa-", "sk-ssh-", "sk-ecdsa-"))
        ):
            idx += 1
        if idx >= len(parts) - 1:
            return None
        ktype = parts[idx]
        blob_b64 = parts[idx + 1]
        comment = " ".join(parts[idx + 2 :]) if idx + 2 < len(parts) else ""
        bits = 0
        if ktype == "ecdsa-sha2-nistp256" or ktype == "ssh-ed25519" or "ed25519" in ktype:
            bits = 256
        elif ktype == "ecdsa-sha2-nistp384":
            bits = 384
        elif ktype == "ecdsa-sha2-nistp521":
            bits = 521
        elif ktype == "ssh-rsa":
            try:
                raw = base64.b64decode(blob_b64)
                off = 0
                l1 = struct.unpack(">I", raw[off : off + 4])[0]
                off += 4 + l1
                l2 = struct.unpack(">I", raw[off : off + 4])[0]
                off += 4 + l2
                l3 = struct.unpack(">I", raw[off : off + 4])[0]
                mod = raw[off + 4 : off + 4 + l3]
                val = int.from_bytes(mod, "big")
                bits = val.bit_length()
            except Exception:
                bits = 0
        elif ktype == "ssh-dss":
            bits = 1024
        return (ktype, bits, comment)

    def _classify_ssh_key(self, ktype: str, bits: int, location: str, label: str) -> None:
        if ktype == "ssh-dss":
            self.add_finding(
                "CRITICAL",
                "OpenSSH Keys",
                f"Disallowed DSA {label} key",
                f"{location} uses ssh-dss (FIPS 186-4 withdrawn).",
                "Remove/retire immediately and replace with ML-DSA (OpenSSH 10.6+) or ECDSA P-384 interim.",
                target=location,
                nist_id="dsa",
                nsa_action=4,
            )
        elif ktype.startswith("ssh-mldsa") or "mldsa" in ktype:
            self.add_finding(
                "OK",
                "OpenSSH Keys",
                f"Post-quantum/hybrid {label} key ({ktype})",
                f"{location} uses ML-DSA hybrid/PQ signature.",
                "None required.",
                target=location,
                nist_id="ml-dsa",
                nsa_action=4,
            )
        elif ktype in ("ssh-ed25519", "ecdsa-sha2-nistp256", "sk-ssh-ed25519@openssh.com", "sk-ecdsa-sha2-nistp256@openssh.com"):
            self.add_finding(
                "HIGH",
                "OpenSSH Keys",
                f"Deprecated <384-bit ECC {label} key ({ktype})",
                f"{location} uses {ktype} (deprecated Dec 30, 2026; disallowed after Dec 31, 2027).",
                "Provision ML-DSA (OpenSSH 10.6+) or interim ECDSA P-384 (`ssh-keygen -t ecdsa -b 384`) alongside this key, register it, then retire the old key.",
                target=location,
                nist_id="eddsa" if "ed25519" in ktype else "ecdsa",
                nsa_action=4,
            )
        elif ktype in ("ecdsa-sha2-nistp384", "ecdsa-sha2-nistp521"):
            self.add_finding(
                "MEDIUM",
                "OpenSSH Keys",
                f"Interim classical {label} key ({ktype})",
                f"{location} uses {ktype} (acceptable interim bridge through Dec 31, 2028).",
                "Plan transition to ML-DSA keys once OpenSSH >= 10.6 is deployed.",
                target=location,
                nist_id="ecdsa",
                nsa_action=4,
            )
        elif ktype == "ssh-rsa":
            if bits and bits < 2048:
                self.add_finding(
                    "CRITICAL",
                    "OpenSSH Keys",
                    f"Disallowed RSA-{bits} {label} key",
                    f"{location} has RSA modulus < 2048 bits.",
                    "Replace immediately with ML-DSA or ECDSA P-384 / RSA >= 3072.",
                    target=location,
                    nist_id="rsassa-pss",
                    nsa_action=4,
                )
            elif bits and bits < 3072 and self.profile == "cnsa2":
                self.add_finding(
                    "HIGH",
                    "OpenSSH Keys",
                    f"Non-CNSA RSA-{bits} {label} key",
                    f"{location} is < 3072 bits (CNSA 1.0 requires >= 3072 bits).",
                    "Replace with ML-DSA-87 or interim ECDSA P-384 / RSA >= 3072.",
                    target=location,
                    nist_id="rsassa-pss",
                    nsa_action=4,
                )
            else:
                self.add_finding(
                    "MEDIUM",
                    "OpenSSH Keys",
                    f"Interim classical RSA-{bits or '?'} {label} key",
                    f"{location} uses RSA (deprecated after Dec 31, 2028; prefer >= 3072 bits per NSA CSA).",
                    "Verify rsa-sha2-512 is used (never ssh-rsa SHA-1) and plan migration to ML-DSA.",
                    target=location,
                    nist_id="rsassa-pss",
                    nsa_action=4,
                )

    def _audit_ssh_config_file(self, path: Path) -> None:
        text = path.read_text(encoding="utf-8", errors="ignore")
        for lineno, line in enumerate(text.splitlines(), 1):
            stripped = line.split("#", 1)[0].strip()
            if not stripped:
                continue
            parts = stripped.split(None, 1)
            if len(parts) < 2:
                continue
            key, val = parts[0].lower(), parts[1].strip()
            algs = [a.strip().lstrip("+-^") for a in val.split(",") if a.strip()]
            algs_lower = [a.lower() for a in algs]

            if key in ("hostkeyalgorithms", "pubkeyacceptedalgorithms", "pubkeyacceptedkeytypes", "casignaturealgorithms"):
                if "ssh-dss" in algs_lower or "ssh-dss-cert-v01@openssh.com" in algs_lower:
                    self.add_finding(
                        "CRITICAL",
                        "OpenSSH Config",
                        f"DSA enabled in {key}",
                        f"{path}:{lineno}: `{stripped}`",
                        "Remove ssh-dss immediately.",
                        target=f"{path}:{lineno}",
                        nist_id="dsa",
                        nsa_action=1,
                    )
                if any(a in ("ecdsa-sha2-nistp256", "ssh-ed25519") for a in algs_lower) and not any("mldsa" in a for a in algs_lower):
                    self.add_finding(
                        "HIGH",
                        "OpenSSH Config",
                        f"Deprecated <384-bit key algorithms explicitly listed in {key}",
                        f"{path}:{lineno}: `{stripped}`",
                        "Prefer ML-DSA (OpenSSH 10.6+) or interim ecdsa-sha2-nistp384 / nistp521 / rsa-sha2-512.",
                        target=f"{path}:{lineno}",
                        nist_id="eddsa",
                        nsa_action=4,
                    )

            elif key == "kexalgorithms":
                bad_kex = [a for a in algs_lower if a in SSH_CRITICAL_KEX]
                if bad_kex:
                    self.add_finding(
                        "CRITICAL",
                        "OpenSSH Config",
                        f"Disallowed SHA-1/weak DH KEX in {path.name}",
                        f"{path}:{lineno}: {', '.join(bad_kex)}",
                        "Remove weak DH/SHA-1 KEX algorithms immediately.",
                        target=f"{path}:{lineno}",
                        nist_id="ffdh",
                        nsa_action=5,
                    )
                has_pq = any(a in SSH_PQ_NIST_KEX or a in SSH_PQ_INTERIM_KEX for a in algs_lower)
                if not has_pq and not val.startswith("+"):
                    self.add_finding(
                        "HIGH",
                        "OpenSSH Config",
                        "Pinned KexAlgorithms overrides PQ hybrid defaults",
                        f"{path}:{lineno}: `{stripped}` excludes mlkem768x25519-sha256 / sntrup761x25519.",
                        "Prepend mlkem768x25519-sha256 (OpenSSH 9.9+/10.x) and remove standalone 256-bit curves.",
                        target=f"{path}:{lineno}",
                        nist_id="ecdh",
                        nsa_action=5,
                    )
                elif any(a in ("ecdh-sha2-nistp256", "curve25519-sha256", "curve25519-sha256@libssh.org") for a in algs_lower):
                    self.add_finding(
                        "HIGH",
                        "OpenSSH Config",
                        "Standalone <384-bit ECC KEX configured",
                        f"{path}:{lineno}: `{stripped}` allows standalone P-256 or X25519 fallback.",
                        "Remove ecdh-sha2-nistp256 and standalone curve25519-sha256 once peers support PQ hybrid or P-384.",
                        target=f"{path}:{lineno}",
                        nist_id="ecdh",
                        nsa_action=5,
                    )

            elif key == "ciphers":
                if any("3des" in a or "arcfour" in a for a in algs_lower):
                    self.add_finding(
                        "CRITICAL",
                        "OpenSSH Config",
                        "Disallowed 3DES/RC4 cipher configured",
                        f"{path}:{lineno}: `{stripped}`",
                        "Restrict Ciphers to aes256-gcm@openssh.com,aes256-ctr.",
                        target=f"{path}:{lineno}",
                        nist_id="tdea",
                        nsa_action=5,
                    )
                elif self.profile == "cnsa2" and any("aes128" in a or "chacha20" in a for a in algs_lower):
                    self.add_finding(
                        "MEDIUM",
                        "OpenSSH Config",
                        "Non-CNSA cipher configured (requires AES-256)",
                        f"{path}:{lineno}: `{stripped}`",
                        "Restrict Ciphers to aes256-gcm@openssh.com,aes256-ctr for CNSA 2.0.",
                        target=f"{path}:{lineno}",
                        nist_id="aes",
                        nsa_action=5,
                    )

    def audit_openssh(self) -> None:
        if not self.virtual:
            caps = self._query_openssh_capabilities()
            self.meta["openssh"] = {
                "version_raw": caps["version_raw"],
                "version_tuple": caps["version_tuple"],
                "supports_mlkem_kex": "mlkem768x25519-sha256" in caps["kex"],
                "supports_sntrup_kex": any(x in caps["kex"] for x in SSH_PQ_INTERIM_KEX),
                "supports_mldsa_keys": any("mldsa" in x for x in caps["key"]),
            }
            if caps["version_raw"]:
                if "mlkem768x25519-sha256" in caps["kex"]:
                    self.add_finding(
                        "OK",
                        "OpenSSH",
                        f"OpenSSH supports NIST ML-KEM hybrid KEX ({caps['version_raw']})",
                        "mlkem768x25519-sha256 is supported.",
                        "Ensure KexAlgorithms does not pin classical-only entries.",
                        target="ssh",
                        nist_id="ml-kem",
                        nsa_action=5,
                    )
                elif any(x in caps["kex"] for x in SSH_PQ_INTERIM_KEX):
                    self.add_finding(
                        "MEDIUM",
                        "OpenSSH",
                        f"OpenSSH supports interim sntrup761 PQ hybrid only ({caps['version_raw']})",
                        "Supports sntrup761x25519-sha512@openssh.com (non-NIST PQ), but lacks NIST ML-KEM hybrid mlkem768x25519-sha256 (added in OpenSSH 9.9, default in 10.0+; ML-DSA host/user keys in 10.6+).",
                        "Upgrade to OpenSSH >= 10.0 (10.6+ for ML-DSA keys) when available; configure KexAlgorithms to prefer sntrup761 and P-384 interim.",
                        target="ssh",
                        nist_id="ml-kem",
                        nsa_action=5,
                    )
                    self.add_action(
                        "Phase 3",
                        "Upgrade OpenSSH to >= 10.0 (10.6+ for hybrid ML-DSA keys) for mlkem768x25519-sha256",
                        "Upgrade OS (e.g., Ubuntu 26.04 ships OpenSSH 10.2; RHEL 10.1+ enables PQ KEX by default)",
                        automated=False,
                    )
                else:
                    self.add_finding(
                        "HIGH",
                        "OpenSSH",
                        f"OpenSSH lacks post-quantum key exchange ({caps['version_raw']})",
                        "Neither mlkem768x25519-sha256 nor sntrup761x25519-sha512@openssh.com is available.",
                        "Upgrade OpenSSH to >= 10.0 immediately.",
                        target="ssh",
                        nist_id="ecdh",
                        nsa_action=5,
                    )

        # Audit SSH config files
        cfg_paths = [
            resolve_under_root(self.root, "/etc/ssh/sshd_config"),
            resolve_under_root(self.root, "/etc/ssh/ssh_config"),
        ]
        for d_rel in ("/etc/ssh/sshd_config.d", "/etc/ssh/ssh_config.d"):
            d = resolve_under_root(self.root, d_rel)
            if d.is_dir():
                cfg_paths.extend(sorted(d.glob("*.conf")))
        for u_cfg in self._user_ssh_dirs():
            if (u_cfg / "config").is_file():
                cfg_paths.append(u_cfg / "config")
            if (u_cfg / "config.d").is_dir():
                cfg_paths.extend(sorted((u_cfg / "config.d").glob("*.conf")))

        seen = set()
        for cp in cfg_paths:
            rcp = str(cp)
            if rcp in seen or not cp.is_file():
                continue
            seen.add(rcp)
            self._audit_ssh_config_file(cp)

        # Audit /etc/ssh/moduli
        moduli = resolve_under_root(self.root, "/etc/ssh/moduli")
        if moduli.is_file():
            lt_2048 = 0
            lt_3072 = 0
            ge_3072 = 0
            for line in moduli.read_text(encoding="utf-8", errors="ignore").splitlines():
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                parts = s.split()
                if len(parts) >= 5 and parts[4].isdigit():
                    bits = int(parts[4])
                    if bits < 2048:
                        lt_2048 += 1
                    elif bits < 3072:
                        lt_3072 += 1
                    else:
                        ge_3072 += 1
            if lt_2048 > 0:
                self.add_finding(
                    "CRITICAL",
                    "OpenSSH Moduli",
                    f"SSH moduli contains {lt_2048} disallowed primes < 2048 bits",
                    f"{moduli}: <2048={lt_2048}, 2048-3071={lt_3072}, >=3072={ge_3072}",
                    "Filter moduli to retain only >= 3072-bit safe primes (automated by `--apply`).",
                    target=str(moduli),
                    nist_id="ffdh",
                    nsa_action=5,
                )
            elif lt_3072 > 0:
                self.add_finding(
                    "HIGH" if self.profile == "cnsa2" else "MEDIUM",
                    "OpenSSH Moduli",
                    f"SSH moduli contains {lt_3072} primes < 3072 bits",
                    f"{moduli}: 2048-3071={lt_3072}, >=3072={ge_3072} (CNSA 1.0 requires >= 3072 bits).",
                    "Filter moduli to retain only >= 3072-bit safe primes (automated by `--apply`).",
                    target=str(moduli),
                    nist_id="ffdh",
                    nsa_action=5,
                )
            elif ge_3072 > 0:
                self.add_finding(
                    "OK",
                    "OpenSSH Moduli",
                    f"All {ge_3072} SSH moduli primes are >= 3072 bits",
                    str(moduli),
                    "None required.",
                    target=str(moduli),
                )

        # Audit SSH host keys
        ssh_etc = resolve_under_root(self.root, "/etc/ssh")
        if ssh_etc.is_dir():
            for pub in sorted(ssh_etc.glob("ssh_host_*_key.pub")):
                line = pub.read_text(encoding="utf-8", errors="ignore").strip()
                info = self._parse_ssh_pubkey_info(line)
                if info:
                    self._classify_ssh_key(info[0], info[1], str(pub), "host")

        # Audit user SSH keys and authorized_keys
        for ssh_dir in self._user_ssh_dirs():
            for pub in sorted(ssh_dir.glob("id_*.pub")):
                line = pub.read_text(encoding="utf-8", errors="ignore").strip()
                info = self._parse_ssh_pubkey_info(line)
                if info:
                    self._classify_ssh_key(info[0], info[1], str(pub), "user")
            auth_keys = ssh_dir / "authorized_keys"
            if auth_keys.is_file():
                for lineno, line in enumerate(auth_keys.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
                    info = self._parse_ssh_pubkey_info(line)
                    if info:
                        self._classify_ssh_key(info[0], info[1], f"{auth_keys}:{lineno}", "authorized_keys")

    def _user_ssh_dirs(self) -> List[Path]:
        dirs: List[Path] = []
        if not self.virtual:
            home_ssh = Path.home() / ".ssh"
            if home_ssh.is_dir():
                dirs.append(home_ssh)
        else:
            root_ssh = resolve_under_root(self.root, "/root/.ssh")
            if root_ssh.is_dir():
                dirs.append(root_ssh)
            home_root = resolve_under_root(self.root, "/home")
            if home_root.is_dir():
                for sub in sorted(home_root.iterdir()):
                    if sub.is_dir() and (sub / ".ssh").is_dir():
                        dirs.append(sub / ".ssh")
        return dirs

    def _inspect_dhparam_file(self, dh_path: Path, ref_from: str) -> None:
        if not dh_path.is_file():
            return
        content = dh_path.read_text(encoding="utf-8", errors="ignore")
        x942_hdr = "BEGIN " + "X9.42 DH PARAMETERS"
        if x942_hdr in content:
            self.add_finding(
                "CRITICAL",
                "TLS/DH",
                "FIPS 186 / X9.42 small-subgroup DH parameters detected",
                f"{dh_path} (referenced by {ref_from}) uses `{x942_hdr}` — explicitly disallowed immediately.",
                "Remove ssl_dhparam (unneeded in TLS 1.3) or regenerate safe-prime >= 3072-bit DH parameters.",
                target=str(dh_path),
                nist_id="ffdh",
                nsa_action=2,
            )
            return
        if shutil.which("openssl"):
            rc, out, _ = run_cmd(["openssl", "dhparam", "-in", str(dh_path), "-text", "-noout"])
            if rc == 0:
                m = re.search(r"\((\d+)\s+bit\)", out)
                if m:
                    bits = int(m.group(1))
                    if bits < 2048:
                        self.add_finding(
                            "CRITICAL",
                            "TLS/DH",
                            f"Disallowed DH parameters ({bits} bits)",
                            f"{dh_path} (ref: {ref_from}) is < 2048 bits.",
                            "Remove or replace with >= 3072-bit safe-prime DH parameters.",
                            target=str(dh_path),
                            nist_id="ffdh",
                            nsa_action=2,
                        )
                    elif bits < 3072:
                        self.add_finding(
                            "HIGH" if self.profile == "cnsa2" else "MEDIUM",
                            "TLS/DH",
                            f"DH parameters below NSA 3072-bit floor ({bits} bits)",
                            f"{dh_path} (ref: {ref_from}) is {bits} bits.",
                            "Prefer TLS 1.3 (no static DH) or upgrade to >= 3072-bit safe-prime DH.",
                            target=str(dh_path),
                            nist_id="ffdh",
                            nsa_action=2,
                        )

    def audit_tls_and_proxies(self) -> None:
        config_roots = [
            ("Nginx", "/etc/nginx"),
            ("Apache", "/etc/apache2"),
            ("Apache", "/etc/httpd"),
            ("Caddy", "/etc/caddy"),
            ("HAProxy", "/etc/haproxy"),
        ]
        for svc, rel_dir in config_roots:
            base = resolve_under_root(self.root, rel_dir)
            if not base.is_dir():
                continue
            for cfg in sorted(base.rglob("*")):
                if not cfg.is_file():
                    continue
                if cfg.suffix.lower() not in (".conf", ".cfg", ".pem", "") and "sites-" not in str(cfg):
                    continue
                if cfg.stat().st_size > 2_000_000:
                    continue
                if ("BEGIN " + "X9.42 DH PARAMETERS") in cfg.read_text(encoding="utf-8", errors="ignore"):
                    self._inspect_dhparam_file(cfg, svc)
                    continue
                text = cfg.read_text(encoding="utf-8", errors="ignore")
                for lineno, line in enumerate(text.splitlines(), 1):
                    s = line.split("#", 1)[0].strip()
                    if not s:
                        continue
                    # Legacy TLS protocol versions
                    if re.search(r"\b(SSLv2|SSLv3|TLSv1\.0|TLSv1\.1|TLSv1(?![\d.]))", s) and not re.search(r"[-+!]\s*(SSLv2|SSLv3|TLSv1\.0|TLSv1\.1|TLSv1(?![\d.]))", s):
                        if re.search(r"(ssl_protocols|SSLProtocol|ssl-default-bind-options|protocols)", s, re.I):
                            self.add_finding(
                                "CRITICAL",
                                f"TLS/{svc}",
                                f"Deprecated TLS/SSL protocol enabled in {svc}",
                                f"{cfg}:{lineno}: `{s}`",
                                "Restrict to `TLSv1.3` (or `TLSv1.3 TLSv1.2` interim with CNSA 1.0 ciphers).",
                                target=f"{cfg}:{lineno}",
                                nsa_action=2,
                            )
                    # Pinned ECDH curves overriding PQC defaults
                    m_curve = re.search(
                        r"(?:ssl_ecdh_curve|SSLOpenSSLConfCmd\s+(?:Curves|Groups)|curves)\s+([^;]+)",
                        s,
                        re.I,
                    )
                    if m_curve:
                        val = m_curve.group(1).strip().strip('"\'')
                        tokens = [t.strip().lower() for t in re.split(r"[:,\s]+", val) if t.strip()]
                        has_hybrid = any(t in TLS_HYBRID_GROUPS for t in tokens)
                        has_weak = any(t in ("prime256v1", "secp256r1", "p-256", "p-224", "x25519") for t in tokens)
                        if not has_hybrid and has_weak:
                            self.add_finding(
                                "HIGH",
                                f"TLS/{svc}",
                                f"{svc} pins classical <384-bit curves without ML-KEM hybrid",
                                f"{cfg}:{lineno}: `{val}` disables OpenSSL 3.5+ X25519MLKEM768 default.",
                                "Update to `X25519MLKEM768:SecP384r1MLKEM1024:secp384r1:secp521r1` (OpenSSL 3.5+) or `secp384r1:secp521r1` interim.",
                                target=f"{cfg}:{lineno}",
                                nist_id="ecdh",
                                nsa_action=2,
                            )
                    # DH params directive
                    m_dh = re.search(r"(?:ssl_dhparam|SSLOpenSSLConfCmd\s+DHParameters)\s+([^;\s]+)", s, re.I)
                    if m_dh:
                        raw_p = m_dh.group(1).strip().strip('"\'')
                        dh_p = resolve_under_root(self.root, raw_p) if raw_p.startswith("/") else (cfg.parent / raw_p)
                        self._inspect_dhparam_file(dh_p, f"{cfg}:{lineno}")

        # Live TLS probes
        for endpoint in self.probe_targets:
            self._probe_tls_endpoint(endpoint)

    def _probe_tls_endpoint(self, endpoint: str) -> None:
        if not shutil.which("openssl"):
            return
        host = endpoint.split(":")[0]
        target = endpoint if ":" in endpoint else f"{endpoint}:443"
        try:
            proc = subprocess.run(
                ["openssl", "s_client", "-connect", target, "-servername", host, "-tls1_3"],
                input="",
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=12,
            )
            out = proc.stdout + "\n" + proc.stderr
        except Exception as exc:
            self.add_finding("INFO", "TLS Probe", f"Probe failed for {target}", str(exc), "Verify endpoint reachability.", target=target)
            return
        grp = re.search(r"Server Temp Key:\s*(.+)", out) or re.search(r"Negotiated TLS1\.3 group:\s*(.+)", out)
        sig = re.search(r"Peer signature type:\s*(.+)", out)
        proto = re.search(r"Protocol\s*:\s*(\S+)", out)
        grp_val = grp.group(1).strip() if grp else "unknown"
        sig_val = sig.group(1).strip() if sig else "unknown"
        proto_val = proto.group(1).strip() if proto else "unknown"
        if "mlkem" in grp_val.lower() or "kyber" in grp_val.lower():
            sev = "OK"
            msg = f"Endpoint {target} negotiated PQ hybrid key exchange ({grp_val})"
        elif proto_val != "TLSv1.3":
            sev = "HIGH"
            msg = f"Endpoint {target} did not negotiate TLS 1.3 ({proto_val}, {grp_val})"
        else:
            sev = "HIGH"
            msg = f"Endpoint {target} negotiated classical TLS 1.3 group ({grp_val})"
        self.add_finding(
            sev,
            "TLS Probe",
            msg,
            f"protocol={proto_val}, group={grp_val}, peer_sig={sig_val}",
            "Upgrade server TLS stack to OpenSSL 3.5+ and enable RFC 10024 X25519MLKEM768 / SecP384r1MLKEM1024.",
            target=target,
            nist_id="ml-kem" if sev == "OK" else "ecdh",
            nsa_action=2,
        )

    def _inspect_x509(self, cert_path: Path) -> None:
        if not shutil.which("openssl"):
            return
        rc, out, _ = run_cmd(["openssl", "x509", "-in", str(cert_path), "-noout", "-text"])
        if rc != 0:
            return
        sig_m = re.search(r"Signature Algorithm:\s*([^\n]+)", out)
        pub_m = re.search(r"Public Key Algorithm:\s*([^\n]+)", out)
        size_m = re.search(r"Public-Key:\s*\((\d+)\s*bit\)", out)
        curve_m = re.search(r"ASN1 OID:\s*([^\n]+)", out)
        nist_curve_m = re.search(r"NIST CURVE:\s*([^\n]+)", out)
        is_ca = bool(re.search(r"CA:TRUE", out))
        issuer_m = re.search(r"Issuer:\s*([^\n]+)", out)
        sig_alg = sig_m.group(1).strip() if sig_m else "unknown"
        pub_alg = pub_m.group(1).strip() if pub_m else "unknown"
        key_bits = int(size_m.group(1)) if size_m else 0
        curve = (nist_curve_m.group(1).strip() if nist_curve_m else (curve_m.group(1).strip() if curve_m else "")).lower()

        def _is_legacy_dsa(alg: str) -> bool:
            low = alg.lower()
            if any(x in low for x in ("ecdsa", "eddsa", "mldsa", "ml-dsa", "slhdsa", "slh-dsa")):
                return False
            return bool(re.search(r"(?:^|[^a-z])dsa(?:$|[^a-z]|encryption|with)", low))

        if _is_legacy_dsa(pub_alg) or _is_legacy_dsa(sig_alg):
            self.add_finding(
                "CRITICAL",
                "X.509 PKI",
                "Disallowed DSA certificate",
                f"{cert_path}: pub={pub_alg}, sig={sig_alg}",
                "Reissue immediately with ML-DSA or interim ECDSA P-384 / RSA >= 3072.",
                target=str(cert_path),
                nist_id="dsa",
                nsa_action=4,
            )
            return
        if "sha1" in sig_alg.lower() or "md5" in sig_alg.lower():
            self.add_finding(
                "CRITICAL",
                "X.509 PKI",
                f"Disallowed weak hash in certificate signature ({sig_alg})",
                str(cert_path),
                "Reissue immediately with SHA-384/SHA-512 or ML-DSA.",
                target=str(cert_path),
                nist_id="sha-1",
                nsa_action=4,
            )
            return
        if "ml-dsa" in pub_alg.lower() or "slh-dsa" in pub_alg.lower():
            self.add_finding(
                "OK",
                "X.509 PKI",
                f"Post-quantum certificate ({pub_alg})",
                str(cert_path),
                "None required.",
                target=str(cert_path),
                nist_id="ml-dsa",
                nsa_action=4,
            )
            self.add_cbom_component(cert_path.name, "certificate", pub_alg, str(cert_path), "ml-dsa", True)
            return
        if "ed25519" in pub_alg.lower() or "p-256" in curve or "prime256v1" in curve or "secp256r1" in curve or "p-224" in curve:
            ca_note = (
                " WARNING: CA certificate using ECDSA P-256 faces Chrome/Edge distrust starting March 15, 2027."
                if is_ca
                else ""
            )
            self.add_finding(
                "HIGH",
                "X.509 PKI",
                f"Deprecated <384-bit ECC certificate ({curve or pub_alg})",
                f"{cert_path}: pub={pub_alg}, curve={curve}, sig={sig_alg}, CA={is_ca}, issuer={issuer_m.group(1).strip() if issuer_m else '?'}.{ca_note}",
                "Replace with ML-DSA-65/87 (private PKI) or interim ECDSA P-384 / RSA >= 3072 before Dec 31, 2027 (Mar 15, 2027 for public P-256 CAs).",
                target=str(cert_path),
                nist_id="ecdsa" if "ec" in pub_alg.lower() else "eddsa",
                nsa_action=4,
            )
            self.add_cbom_component(cert_path.name, "certificate", f"{pub_alg} ({curve})", str(cert_path), "ecdsa", False)
            return
        if "rsa" in pub_alg.lower():
            if key_bits and key_bits < 2048:
                self.add_finding(
                    "CRITICAL",
                    "X.509 PKI",
                    f"Disallowed RSA-{key_bits} certificate",
                    str(cert_path),
                    "Reissue immediately with ML-DSA or RSA >= 3072 / P-384.",
                    target=str(cert_path),
                    nist_id="rsassa-pkcs1-v1_5",
                    nsa_action=4,
                )
            elif key_bits and key_bits < 3072 and (self.profile == "cnsa2" or is_ca):
                self.add_finding(
                    "HIGH",
                    "X.509 PKI",
                    f"RSA-{key_bits} certificate below 3072-bit root/CNSA 1.0 floor",
                    f"{cert_path}: CA={is_ca}",
                    "Reissue root/CA and CNSA certificates with RSA >= 3072, P-384, or ML-DSA.",
                    target=str(cert_path),
                    nist_id="rsassa-pkcs1-v1_5",
                    nsa_action=3,
                )
            else:
                self.add_finding(
                    "MEDIUM",
                    "X.509 PKI",
                    f"Interim classical RSA-{key_bits or '?'} certificate",
                    f"{cert_path}: sig={sig_alg}",
                    "Plan transition to ML-DSA / Merkle Tree Certificates ahead of Dec 31, 2028 deprecation.",
                    target=str(cert_path),
                    nist_id="rsassa-pkcs1-v1_5",
                    nsa_action=4,
                )
            return
        if "p-384" in curve or "secp384r1" in curve or "p-521" in curve or "secp521r1" in curve:
            self.add_finding(
                "MEDIUM",
                "X.509 PKI",
                f"Interim classical ECC certificate ({curve})",
                f"{cert_path}: sig={sig_alg}",
                "Acceptable interim bridge through Dec 31, 2028; plan migration to ML-DSA.",
                target=str(cert_path),
                nist_id="ecdsa",
                nsa_action=4,
            )

    def audit_x509_certificates(self) -> None:
        cert_dirs = [
            resolve_under_root(self.root, "/etc/ssl/private"),
            resolve_under_root(self.root, "/etc/letsencrypt/live"),
            resolve_under_root(self.root, "/etc/pki/tls/certs"),
            resolve_under_root(self.root, "/usr/local/share/ca-certificates"),
        ]
        # Also allow custom certs placed directly under <root>/etc/ssl/certs if not the Mozilla bundle
        etc_ssl_certs = resolve_under_root(self.root, "/etc/ssl/certs")
        candidates: List[Path] = []
        for cd in cert_dirs:
            if cd.is_dir():
                for p in sorted(cd.rglob("*")):
                    if p.is_file() and p.suffix.lower() in (".pem", ".crt", ".cer"):
                        candidates.append(p)
        if etc_ssl_certs.is_dir() and self.virtual:
            for p in sorted(etc_ssl_certs.glob("*")):
                if p.is_file() and p.name != "ca-certificates.crt" and p.suffix.lower() in (".pem", ".crt", ".cer"):
                    candidates.append(p)
        for sd in self.scan_dirs:
            if sd.is_dir():
                for root_d, dirs, files in os.walk(sd):
                    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                    for fn in files:
                        if Path(fn).suffix.lower() in (".pem", ".crt", ".cer"):
                            candidates.append(Path(root_d) / fn)

        seen = set()
        for c in candidates:
            if str(c) in seen:
                continue
            seen.add(str(c))
            try:
                head = c.read_text(encoding="utf-8", errors="ignore")[:4096]
            except OSError:
                continue
            if ("BEGIN " + "CERTIFICATE") in head:
                self._inspect_x509(c)

    def audit_vpn_ipsec_wireguard(self) -> None:
        ipsec_paths = [
            resolve_under_root(self.root, "/etc/ipsec.conf"),
        ]
        for rel in ("/etc/ipsec.d", "/etc/strongswan", "/etc/strongswan.d", "/etc/swanctl"):
            d = resolve_under_root(self.root, rel)
            if d.is_dir():
                ipsec_paths.extend(sorted(d.rglob("*.conf")))
        for p in ipsec_paths:
            if not p.is_file():
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            for lineno, line in enumerate(text.splitlines(), 1):
                s = line.split("#", 1)[0].strip()
                if not s:
                    continue
                low = s.lower()
                if any(k in low for k in ("ike=", "esp=", "proposals", "ike_proposals", "esp_proposals")):
                    for grp, desc in IKE_WEAK_GROUPS.items():
                        if re.search(rf"(?<![a-z0-9]){re.escape(grp)}(?![a-z0-9])", low):
                            self.add_finding(
                                "CRITICAL",
                                "VPN/IPsec",
                                f"Disallowed/vulnerable DH group in IPsec: {grp}",
                                f"{p}:{lineno}: {desc} (`{s}`)",
                                "Immediately remove IKE groups 22/23/24 and <2048-bit MODP; migrate to ke1_mlkem768/1024 or interim ecp384/modp3072+.",
                                target=f"{p}:{lineno}",
                                nist_id="ffdh",
                                nsa_action=1,
                            )
                    if re.search(r"\b(3des|des|sha1|md5)\b", low):
                        self.add_finding(
                            "CRITICAL",
                            "VPN/IPsec",
                            "Disallowed legacy cipher/hash in IPsec proposal",
                            f"{p}:{lineno}: `{s}`",
                            "Replace with aes256gcm16-prfsha384 and ML-KEM/ecp384.",
                            target=f"{p}:{lineno}",
                            nist_id="tdea",
                            nsa_action=1,
                        )
                    has_mlkem = "mlkem" in low or "ke1_mlkem" in low
                    if not has_mlkem and re.search(r"\b(ecp256|ecp224|curve25519|x25519|dh19)\b", low):
                        self.add_finding(
                            "HIGH",
                            "VPN/IPsec",
                            "Standalone <384-bit ECC DH group in IPsec proposal",
                            f"{p}:{lineno}: `{s}`",
                            "Add RFC 9370 `ke1_mlkem768`/`ke1_mlkem1024` hybrid key exchange, or interim `ecp384`.",
                            target=f"{p}:{lineno}",
                            nist_id="ecdh",
                            nsa_action=6,
                        )

        wg_dir = resolve_under_root(self.root, "/etc/wireguard")
        if wg_dir.is_dir():
            for p in sorted(wg_dir.glob("*.conf")):
                if not p.is_file():
                    continue
                text = p.read_text(encoding="utf-8", errors="ignore")
                blocks = re.split(r"(?im)^\[Peer\]\s*$", text)
                for idx, blk in enumerate(blocks[1:], 1):
                    if not re.search(r"(?im)^\s*PresharedKey\s*=\s*\S+", blk):
                        self.add_finding(
                            "HIGH",
                            "VPN/WireGuard",
                            f"WireGuard peer #{idx} lacks PresharedKey (HNDL exposure)",
                            f"{p}: WireGuard Curve25519 handshake alone is vulnerable to harvest-now-decrypt-later and <384-bit ECC deprecation.",
                            "Configure a 256-bit `PresharedKey` (generated via `wg genpsk`) or deploy Rosenpass PQ key-exchange automation.",
                            target=f"{p}:peer-{idx}",
                            nist_id="ecdh",
                            nsa_action=6,
                        )

    def audit_language_runtimes(self) -> None:
        runtimes: Dict[str, Any] = {}

        # Python SSL
        py_ssl = ssl.OPENSSL_VERSION
        py_vt = parse_version_tuple(py_ssl)
        runtimes["python"] = {"version": platform.python_version(), "openssl": py_ssl}
        if py_vt >= (3, 5, 0):
            self.add_finding("OK", "Runtime/Python", f"Python linked to PQC-capable {py_ssl}", "", "None required.", target="python3", nist_id="ml-kem")
        else:
            self.add_finding(
                "HIGH",
                "Runtime/Python",
                f"Python SSL links OpenSSL < 3.5 ({py_ssl})",
                "Standard-library `ssl`/`urllib` cannot negotiate X25519MLKEM768 until linked against OpenSSL 3.5+.",
                "Upgrade OS OpenSSL to >= 3.5.0 or use containers built on Debian 13 / Ubuntu 26.04 / RHEL 10.1.",
                target="python3",
                nist_id="ecdh",
                nsa_action=5,
            )

        # Node.js
        if shutil.which("node"):
            rc, out, _ = run_cmd(["node", "-p", "process.version + '|' + process.versions.openssl"])
            if rc == 0 and "|" in out:
                nver, nossl = out.strip().split("|", 1)
                runtimes["node"] = {"version": nver, "openssl": nossl}
                if parse_version_tuple(nossl) >= (3, 5, 0):
                    self.add_finding(
                        "OK",
                        "Runtime/Node.js",
                        f"Node.js {nver} bundles PQC-native OpenSSL {nossl}",
                        "Native ML-KEM/ML-DSA and default TLS 1.3 X25519MLKEM768 available independently of system OpenSSL.",
                        "Verify apps do not pin legacy `ecdhCurve` in `tls.createSecureContext`.",
                        target="node",
                        nist_id="ml-kem",
                    )
                    self.add_cbom_component("Node.js OpenSSL", "library", f"OpenSSL {nossl}", "node", "ml-kem", True)
                else:
                    self.add_finding(
                        "HIGH",
                        "Runtime/Node.js",
                        f"Node.js {nver} bundles OpenSSL < 3.5 ({nossl})",
                        "Upgrade Node.js to a build shipping OpenSSL >= 3.5.0.",
                        "Upgrade Node.js to latest 22.23+ / 24.x LTS.",
                        target="node",
                        nist_id="ecdh",
                    )

        # Go
        if shutil.which("go"):
            rc, out, _ = run_cmd(["go", "version"])
            if rc == 0:
                gver = out.strip()
                gvt = parse_version_tuple(gver)
                godebug = os.environ.get("GODEBUG", "")
                runtimes["go"] = {"version": gver, "godebug": godebug}
                if gvt >= (1, 24, 0):
                    if "tlsmlkem=0" in godebug:
                        self.add_finding(
                            "HIGH",
                            "Runtime/Go",
                            "Go ML-KEM disabled via GODEBUG=tlsmlkem=0",
                            f"{gver}, GODEBUG={godebug}",
                            "Remove `tlsmlkem=0` from GODEBUG immediately.",
                            target="go",
                            nist_id="ml-kem",
                            nsa_action=5,
                        )
                    else:
                        self.add_finding(
                            "OK",
                            "Runtime/Go",
                            f"Go {gvt[0]}.{gvt[1]}.{gvt[2]} enables native crypto/mlkem & X25519MLKEM768",
                            gver,
                            "None required (verify TLS configs do not restrict CurvePreferences to classical-only).",
                            target="go",
                            nist_id="ml-kem",
                        )
                        self.add_cbom_component("Go stdlib crypto/tls", "library", gver, "go", "ml-kem", True)
                else:
                    self.add_finding(
                        "HIGH",
                        "Runtime/Go",
                        f"Go < 1.24 lacks native crypto/mlkem ({gver})",
                        "Upgrade Go toolchain to >= 1.24 and rebuild binaries.",
                        "Install Go 1.24+.",
                        target="go",
                        nist_id="ecdh",
                    )

        # Java
        if shutil.which("java"):
            rc, out, err = run_cmd(["java", "-version"])
            jver = (err or out).strip().splitlines()[0] if (err or out).strip() else ""
            runtimes["java"] = {"version": jver}
            m_j = re.search(r'"(\d+)', jver)
            major = int(m_j.group(1)) if m_j else 0
            if major >= 24:
                self.add_finding("OK", "Runtime/Java", f"JDK {major} includes JEP 496/497 (ML-KEM & ML-DSA)", jver, "None required.", target="java", nist_id="ml-kem")
            elif major > 0:
                self.add_finding(
                    "MEDIUM",
                    "Runtime/Java",
                    f"JDK {major} lacks built-in ML-KEM/ML-DSA (requires JDK 24+)",
                    f"{jver}: Pre-JDK 24 releases do not include JEP 496 (ML-KEM) or JEP 497 (ML-DSA).",
                    "Plan upgrade to JDK 24+ (or JDK 25 LTS) or integrate BouncyCastle >= 1.79 for PQC.",
                    target="java",
                    nist_id="ml-kem",
                    nsa_action=5,
                )

        # Rust
        if shutil.which("rustc"):
            rc, out, _ = run_cmd(["rustc", "--version"])
            if rc == 0:
                runtimes["rust"] = {"version": out.strip()}
                self.add_finding(
                    "INFO",
                    "Runtime/Rust",
                    f"Rust toolchain present ({out.strip()})",
                    "For PQ TLS in Rust crates, verify rustls uses the `aws-lc-rs` crypto provider rather than `ring`.",
                    "Enable `aws-lc-rs` feature in `rustls` to negotiate X25519MLKEM768.",
                    target="rustc",
                )

        # curl
        if shutil.which("curl"):
            rc, out, _ = run_cmd(["curl", "--version"])
            if rc == 0 and out.strip():
                first = out.splitlines()[0]
                runtimes["curl"] = {"version": first}
                m_o = re.search(r"OpenSSL/(\d+\.\d+\.\d+)", first)
                if m_o and parse_version_tuple(m_o.group(1)) < (3, 5, 0):
                    self.add_finding(
                        "MEDIUM",
                        "Runtime/curl",
                        f"curl links OpenSSL {m_o.group(1)} (< 3.5.0)",
                        first,
                        "Upgrade system OpenSSL/curl package to negotiate X25519MLKEM768 on outbound HTTPS.",
                        target="curl",
                        nsa_action=5,
                    )

        # Git signing key check
        if shutil.which("git"):
            rc, sk, _ = run_cmd(["git", "config", "--global", "user.signingkey"])
            if rc == 0 and sk.strip():
                sk_p = Path(os.path.expanduser(sk.strip()))
                runtimes["git_signingkey"] = str(sk_p)
                if sk_p.is_file() and sk_p.suffix == ".pub":
                    info = self._parse_ssh_pubkey_info(sk_p.read_text(encoding="utf-8", errors="ignore"))
                    if info:
                        self._classify_ssh_key(info[0], info[1], str(sk_p), "git-signing")

        self.meta["runtimes"] = runtimes

    def audit_workspace_cbom(self) -> None:
        scanned_files = 0
        max_files = 1500
        for base in self.scan_dirs:
            if not base.is_dir():
                continue
            for root_d, dirs, files in os.walk(base):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for fn in files:
                    if scanned_files >= max_files:
                        self.add_finding(
                            "INFO",
                            "Workspace CBOM",
                            f"Workspace scan capped at {max_files} files",
                            f"Additional files under {base} were skipped for speed.",
                            "Invoke with narrower `--scan-dir` paths for full coverage.",
                            target=str(base),
                        )
                        return
                    fpath = Path(root_d) / fn
                    if fn not in MANIFEST_FILES and fpath.suffix.lower() not in SOURCE_EXTS:
                        continue
                    try:
                        if fpath.stat().st_size > 1_000_000:
                            continue
                        content = fpath.read_text(encoding="utf-8", errors="ignore")
                    except OSError:
                        continue
                    scanned_files += 1

                    for pat, label in PAIRING_PATTERNS:
                        if re.search(pat, content, re.I):
                            self.add_finding(
                                "CRITICAL",
                                "Workspace CBOM",
                                f"Pairing-based cryptography detected: {label}",
                                f"Found matching pattern `{pat}` in {fpath}.",
                                "Immediate mitigation tier (Dec 30, 2026 USG Joint Statement): isolate exposure, assess migration to PQC/STARK/hash-based alternatives.",
                                target=str(fpath),
                                nsa_action=1,
                            )
                            self.add_cbom_component(label, "library", "pairing-ecc", str(fpath), None, False)
                            break

                    for pat, label, nid in CRITICAL_SOURCE_PATTERNS:
                        if re.search(pat, content):
                            self.add_finding(
                                "CRITICAL",
                                "Workspace CBOM",
                                label,
                                f"Found matching pattern in {fpath}.",
                                "Mitigate immediately: replace DSA and FIPS 186/X9.42 small-subgroup DH.",
                                target=str(fpath),
                                nist_id=nid,
                                nsa_action=1,
                            )

                    for pat, label, nid in HIGH_SOURCE_PATTERNS:
                        if re.search(pat, content):
                            self.add_finding(
                                "HIGH",
                                "Workspace CBOM",
                                label,
                                f"Found matching pattern in {fpath}.",
                                "Migrate off standalone <384-bit ECC (P-256/Ed25519/ES256) to ML-DSA/ML-KEM or interim P-384/ES384.",
                                target=str(fpath),
                                nist_id=nid,
                                nsa_action=1,
                            )

                    if fn == "Cargo.toml" and "rustls" in content and "aws-lc-rs" not in content:
                        self.add_finding(
                            "MEDIUM",
                            "Workspace CBOM",
                            "Rust `rustls` dependency without `aws-lc-rs`",
                            f"{fpath}: default `ring` backend lacks X25519MLKEM768.",
                            "Enable the `aws-lc-rs` feature in `rustls` to negotiate hybrid PQ TLS 1.3.",
                            target=str(fpath),
                        )

    def build_report(self) -> Dict[str, Any]:
        counts = {k: 0 for k in SEVERITY_ORDER}
        for f in self.findings:
            counts[f["severity"]] = counts.get(f["severity"], 0) + 1
        sorted_findings = sorted(self.findings, key=lambda x: (SEVERITY_ORDER.get(x["severity"], 9), x["category"]))
        return {
            "meta": self.meta,
            "summary": counts,
            "findings": sorted_findings,
            "cbom": {
                "bomFormat": "CycloneDX",
                "specVersion": "1.6",
                "components": self.cbom,
            },
            "recommended_actions": self.actions,
        }


def compute_ssh_algorithms(caps: Dict[str, Any], profile: str, allow_legacy_fallback: bool) -> Dict[str, str]:
    """Build capability-verified OpenSSH algorithm lists with zero disallowed/weak entries."""
    avail_kex = set(caps.get("kex") or [])
    avail_key = set(caps.get("key") or [])
    use_filter = bool(avail_kex)

    kex_pref = [
        "mlkem768x25519-sha256",
        "sntrup761x25519-sha512@openssh.com",
        "ecdh-sha2-nistp384",
        "ecdh-sha2-nistp521",
        "diffie-hellman-group16-sha512",
        "diffie-hellman-group18-sha512",
    ]
    if profile == "cnsa2":
        # Pure CNSA 1.0/2.0 order when available (no sntrup unless needed)
        kex_pref = [
            "mlkem768x25519-sha256",
            "ecdh-sha2-nistp384",
            "ecdh-sha2-nistp521",
            "diffie-hellman-group16-sha512",
            "diffie-hellman-group18-sha512",
        ]
    if allow_legacy_fallback:
        kex_pref.append("curve25519-sha256")

    if use_filter:
        kex = [k for k in kex_pref if k in avail_kex]
        if not kex:
            kex = ["ecdh-sha2-nistp384", "diffie-hellman-group16-sha512"]
    else:
        kex = [k for k in kex_pref if k != "sntrup761x25519-sha512@openssh.com"]

    key_pref = [
        "ssh-mldsa65",
        "ssh-mldsa44-ed25519",
        "ssh-mldsa87",
        "ecdsa-sha2-nistp384-cert-v01@openssh.com",
        "ecdsa-sha2-nistp384",
        "ecdsa-sha2-nistp521-cert-v01@openssh.com",
        "ecdsa-sha2-nistp521",
        "rsa-sha2-512-cert-v01@openssh.com",
        "rsa-sha2-512",
    ]
    if profile == "commercial":
        key_pref.extend(["rsa-sha2-256-cert-v01@openssh.com", "rsa-sha2-256"])

    if avail_key:
        # ssh -Q key emits base key types; keep cert variants alongside matching base
        keys = []
        for k in key_pref:
            base = k.replace("-cert-v01@openssh.com", "")
            if k in avail_key or base in avail_key or (base == "rsa-sha2-512" and "ssh-rsa" in avail_key) or (base == "rsa-sha2-256" and "ssh-rsa" in avail_key):
                keys.append(k)
        if not keys:
            keys = ["ecdsa-sha2-nistp384", "ecdsa-sha2-nistp521", "rsa-sha2-512"]
    else:
        keys = [
            "ecdsa-sha2-nistp384-cert-v01@openssh.com",
            "ecdsa-sha2-nistp384",
            "ecdsa-sha2-nistp521-cert-v01@openssh.com",
            "ecdsa-sha2-nistp521",
            "rsa-sha2-512-cert-v01@openssh.com",
            "rsa-sha2-512",
        ]

    # Note: ssh-dss is strictly omitted from all lists.
    return {
        "KexAlgorithms": ",".join(kex),
        "Ciphers": "aes256-gcm@openssh.com,aes256-ctr",
        "MACs": "hmac-sha2-512-etm@openssh.com,hmac-sha2-256-etm@openssh.com"
        if profile == "commercial"
        else "hmac-sha2-512-etm@openssh.com",
        "HostKeyAlgorithms": ",".join(keys),
        "PubkeyAcceptedAlgorithms": ",".join(keys),
        "CASignatureAlgorithms": ",".join(k for k in keys if "-cert-" not in k),
    }


def render_nginx_tls_snippet(has_openssl_35: bool, profile: str) -> str:
    if has_openssl_35:
        curves = (
            "SecP384r1MLKEM1024:secp384r1:secp521r1"
            if profile == "cnsa2"
            else "X25519MLKEM768:SecP384r1MLKEM1024:secp384r1:secp521r1"
        )
        return (
            "# Generated by pqc_agent.py (OpenSSL >= 3.5.0 detected — RFC 10024 hybrid ML-KEM enabled)\n"
            f"# Profile: {profile}\n"
            "ssl_protocols TLSv1.3;\n"
            f"ssl_ecdh_curve {curves};\n"
            "ssl_prefer_server_ciphers off;\n"
            "ssl_conf_command Ciphersuites TLS_AES_256_GCM_SHA384;\n"
        )
    return (
        "# Generated by pqc_agent.py (OpenSSL < 3.5.0 interim classical CNSA 1.0 bridge)\n"
        f"# Profile: {profile} — Upgrade OpenSSL to >= 3.5.0 to enable RFC 10024 X25519MLKEM768\n"
        "ssl_protocols TLSv1.3 TLSv1.2;\n"
        "ssl_ecdh_curve secp384r1:secp521r1;\n"
        "ssl_ciphers ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384;\n"
        "ssl_prefer_server_ciphers on;\n"
    )


def render_openssl_cnf_snippet(has_openssl_35: bool, profile: str) -> str:
    if has_openssl_35:
        groups = (
            "SecP384r1MLKEM1024:secp384r1:secp521r1"
            if profile == "cnsa2"
            else "X25519MLKEM768:SecP384r1MLKEM1024:secp384r1:secp521r1"
        )
        return (
            f"# Include under [system_default_sect] on OpenSSL >= 3.5.0 ({profile})\n"
            "MinProtocol = TLSv1.3\n"
            f"Groups = {groups}\n"
            "Ciphersuites = TLS_AES_256_GCM_SHA384\n"
        )
    return (
        f"# Include under [system_default_sect] for interim OpenSSL < 3.5.0 ({profile})\n"
        "MinProtocol = TLSv1.2\n"
        "Groups = secp384r1:secp521r1\n"
        "CipherString = ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384\n"
    )


class BackupManager:
    def __init__(self, state_dir: Path, root: Path, profile: str):
        self.state_dir = state_dir
        self.backups_dir = state_dir / "backups"
        self.backup_id = utc_now_str()
        self.dir = self.backups_dir / self.backup_id
        self.manifest: Dict[str, Any] = {
            "backup_id": self.backup_id,
            "created_at": utc_iso(),
            "root": str(root),
            "profile": profile,
            "modified_files": [],
            "created_files": [],
        }
        self._backed_up = set()
        self._created_set = set()

    def _ensure_dir(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)

    def record_before_write(self, target: Path) -> None:
        self._ensure_dir()
        t_str = str(target)
        if t_str in self._backed_up or t_str in self._created_set:
            return
        if target.exists():
            safe_name = f"{len(self.manifest['modified_files']):03d}_{target.name}"
            bcopy = self.dir / safe_name
            shutil.copy2(str(target), str(bcopy))
            mode = os.stat(str(target)).st_mode & 0o777
            self.manifest["modified_files"].append(
                {"target": t_str, "backup_copy": str(bcopy), "mode": mode}
            )
            self._backed_up.add(t_str)
        else:
            self.manifest["created_files"].append(t_str)
            self._created_set.add(t_str)

    def save_manifest(self) -> Path:
        self._ensure_dir()
        mpath = self.dir / "manifest.json"
        mpath.write_text(json.dumps(self.manifest, indent=2) + "\n", encoding="utf-8")
        return mpath


def rollback_backup(state_dir: Path, backup_id: str, root: Path) -> int:
    backups_dir = state_dir / "backups"
    if not backups_dir.is_dir():
        print(f"[rollback] No backups directory found at {backups_dir}", file=sys.stderr)
        return 1
    if backup_id == "latest":
        candidates = sorted([p for p in backups_dir.iterdir() if p.is_dir() and (p / "manifest.json").is_file()])
        if not candidates:
            print("[rollback] No backup manifests found.", file=sys.stderr)
            return 1
        target_dir = candidates[-1]
    else:
        target_dir = backups_dir / backup_id
    mpath = target_dir / "manifest.json"
    if not mpath.is_file():
        print(f"[rollback] Manifest not found: {mpath}", file=sys.stderr)
        return 1

    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    print(f"[rollback] Restoring backup {manifest['backup_id']} (profile={manifest.get('profile')}) ...")

    for entry in manifest.get("modified_files", []):
        dst = Path(entry["target"])
        src = Path(entry["backup_copy"])
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(str(src), str(dst))
            if "mode" in entry:
                os.chmod(str(dst), entry["mode"])
            print(f"  [restored] {dst}")

    for created in manifest.get("created_files", []):
        p = Path(created)
        if p.is_file() or p.is_symlink():
            p.unlink()
            print(f"  [removed]  {p}")

    if not is_virtual_root(root) and shutil.which("sshd"):
        rc, _, err = run_cmd(["sshd", "-t"])
        if rc != 0:
            print(f"  [warn] sshd -t reported: {err.strip()}", file=sys.stderr)
    print("[rollback] Complete.")
    return 0


def list_backups(state_dir: Path) -> int:
    backups_dir = state_dir / "backups"
    if not backups_dir.is_dir():
        print("No backups found.")
        return 0
    items = sorted([p for p in backups_dir.iterdir() if p.is_dir() and (p / "manifest.json").is_file()])
    if not items:
        print("No backups found.")
        return 0
    for d in items:
        m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        print(
            f"{m['backup_id']} | {m.get('created_at')} | profile={m.get('profile')} "
            f"| root={m.get('root')} | modified={len(m.get('modified_files', []))} created={len(m.get('created_files', []))}"
        )
    return 0


def write_text_atomic(path: Path, content: str, mode: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".pqc_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.chmod(tmp_name, mode)
        os.replace(tmp_name, str(path))
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def apply_remediations(args: argparse.Namespace, auditor: Auditor) -> int:
    root = Path(args.root).resolve()
    virtual = is_virtual_root(root)
    state_dir = Path(args.state_dir) if args.state_dir else default_state_dir(root)
    bm = BackupManager(state_dir, root, args.profile)

    caps = {} if virtual else auditor._query_openssh_capabilities()
    ossl = {"version_tuple": (0, 0, 0)} if virtual else auditor._detect_openssl_info()
    has_ossl_35 = ossl.get("version_tuple", (0, 0, 0)) >= (3, 5, 0)
    ssh_algs = compute_ssh_algorithms(caps, args.profile, args.allow_legacy_ssh_fallback)

    applied_log: List[str] = []

    # 1. Optional OS package updates
    if args.apply_packages and not virtual:
        prefix: List[str] = []
        if os.geteuid() != 0:
            if shutil.which("sudo") and run_cmd(["sudo", "-n", "true"])[0] == 0:
                prefix = ["sudo", "-n"]
            else:
                print("[apply] Skipping --apply-packages: neither root nor passwordless sudo available.")
                prefix = ["__SKIP__"]
        if prefix != ["__SKIP__"]:
            if shutil.which("apt-get"):
                env = os.environ.copy()
                env["DEBIAN_FRONTEND"] = "noninteractive"
                rc_u, _, err_u = run_cmd(prefix + ["apt-get", "update", "-qq"], timeout=120, env=env)
                pkgs = []
                for cand in ("openssl", "libssl3t64", "libssl3", "openssh-client", "openssh-server", "ca-certificates", "gnutls-bin", "curl"):
                    if run_cmd(["dpkg", "-s", cand])[0] == 0:
                        pkgs.append(cand)
                if rc_u == 0 and pkgs:
                    rc_i, out_i, err_i = run_cmd(
                        prefix + ["apt-get", "install", "--only-upgrade", "-y"] + pkgs,
                        timeout=300,
                        env=env,
                    )
                    if rc_i == 0:
                        applied_log.append(f"Upgraded apt crypto packages: {', '.join(pkgs)}")
                    else:
                        print(f"[apply] Package upgrade warning: {err_i.strip()}", file=sys.stderr)
                elif rc_u != 0:
                    print(f"[apply] apt-get update warning: {err_u.strip()}", file=sys.stderr)
            elif shutil.which("dnf"):
                rc_i, _, err_i = run_cmd(
                    prefix + ["dnf", "upgrade", "-y", "openssl", "openssh-clients", "openssh-server", "ca-certificates", "curl"],
                    timeout=300,
                )
                if rc_i == 0:
                    applied_log.append("Upgraded dnf crypto packages")
                else:
                    print(f"[apply] dnf upgrade warning: {err_i.strip()}", file=sys.stderr)
            elif shutil.which("update-crypto-policies"):
                rc_c, _, _ = run_cmd(prefix + ["update-crypto-policies", "--set", "DEFAULT:PQ"])
                if rc_c == 0:
                    applied_log.append("Set system crypto-policy to DEFAULT:PQ")

    # 2. SSH client hardening drop-in
    sys_ssh_cfg_d = resolve_under_root(root, "/etc/ssh/ssh_config.d")
    client_dropin_body = (
        "# Managed by pqc_agent.py — Dec 30, 2026 USG/NIST/NSA PQC hardening\n"
        f"# Profile: {args.profile}\n"
        "Host *\n"
        f"    KexAlgorithms {ssh_algs['KexAlgorithms']}\n"
        f"    Ciphers {ssh_algs['Ciphers']}\n"
        f"    MACs {ssh_algs['MACs']}\n"
        f"    HostKeyAlgorithms {ssh_algs['HostKeyAlgorithms']}\n"
        f"    PubkeyAcceptedAlgorithms {ssh_algs['PubkeyAcceptedAlgorithms']}\n"
    )
    if (virtual and resolve_under_root(root, "/etc/ssh").is_dir()) or (
        sys_ssh_cfg_d.is_dir() and os.access(str(sys_ssh_cfg_d), os.W_OK)
    ):
        target = sys_ssh_cfg_d / "99-pqc-hardening.conf"
        bm.record_before_write(target)
        write_text_atomic(target, client_dropin_body, 0o644)
        applied_log.append(f"Wrote SSH client hardening drop-in: {target}")
    elif not virtual:
        user_ssh = Path.home() / ".ssh"
        user_ssh.mkdir(mode=0o700, parents=True, exist_ok=True)
        user_dropin = user_ssh / "config.d" / "99-pqc-hardening.conf"
        bm.record_before_write(user_dropin)
        write_text_atomic(user_dropin, client_dropin_body, 0o600)
        user_cfg = user_ssh / "config"
        inc_line = "Include ~/.ssh/config.d/*.conf\n"
        existing = user_cfg.read_text(encoding="utf-8", errors="ignore") if user_cfg.is_file() else ""
        if inc_line.strip() not in existing:
            bm.record_before_write(user_cfg)
            write_text_atomic(user_cfg, inc_line + ("\n" + existing if existing else ""), 0o600)
        applied_log.append(f"Wrote user-level SSH client hardening drop-in: {user_dropin}")

    # 3. SSH daemon drop-in, moduli filtering, and host P-384 key
    sys_sshd_cfg_d = resolve_under_root(root, "/etc/ssh/sshd_config.d")
    sshd_touched = False
    if (virtual and resolve_under_root(root, "/etc/ssh").is_dir()) or (
        sys_sshd_cfg_d.is_dir() and os.access(str(sys_sshd_cfg_d), os.W_OK)
    ):
        sshd_dropin = sys_sshd_cfg_d / "99-pqc-hardening.conf"
        sshd_body = (
            "# Managed by pqc_agent.py — Dec 30, 2026 USG/NIST/NSA PQC hardening\n"
            f"# Profile: {args.profile}\n"
            f"KexAlgorithms {ssh_algs['KexAlgorithms']}\n"
            f"Ciphers {ssh_algs['Ciphers']}\n"
            f"MACs {ssh_algs['MACs']}\n"
            f"HostKeyAlgorithms {ssh_algs['HostKeyAlgorithms']}\n"
            f"PubkeyAcceptedAlgorithms {ssh_algs['PubkeyAcceptedAlgorithms']}\n"
            f"CASignatureAlgorithms {ssh_algs['CASignatureAlgorithms']}\n"
        )
        bm.record_before_write(sshd_dropin)
        write_text_atomic(sshd_dropin, sshd_body, 0o644)
        applied_log.append(f"Wrote SSH daemon hardening drop-in: {sshd_dropin}")
        sshd_touched = True

        # Filter /etc/ssh/moduli >= 3072 bits
        moduli = resolve_under_root(root, "/etc/ssh/moduli")
        if moduli.is_file() and os.access(str(moduli), os.W_OK):
            orig_lines = moduli.read_text(encoding="utf-8", errors="ignore").splitlines(True)
            kept = []
            strong_count = 0
            for ln in orig_lines:
                s = ln.strip()
                if not s or s.startswith("#"):
                    kept.append(ln)
                    continue
                parts = s.split()
                if len(parts) >= 5 and parts[4].isdigit() and int(parts[4]) >= 3072:
                    kept.append(ln)
                    strong_count += 1
            if strong_count > 0 and len(kept) < len(orig_lines):
                bm.record_before_write(moduli)
                write_text_atomic(moduli, "".join(kept), 0o644)
                applied_log.append(f"Filtered {moduli} to retain {strong_count} primes >= 3072 bits")

        # Generate interim ECDSA P-384 host key if no P-384 or ML-DSA host key exists
        etc_ssh = resolve_under_root(root, "/etc/ssh")
        has_strong_host = any(
            p.exists()
            for p in (
                list(etc_ssh.glob("ssh_host_mldsa*_key"))
                + [etc_ssh / "ssh_host_ecdsa384_key"]
            )
        )
        if not has_strong_host and shutil.which("ssh-keygen") and os.access(str(etc_ssh), os.W_OK):
            hk = etc_ssh / "ssh_host_ecdsa384_key"
            hk_pub = etc_ssh / "ssh_host_ecdsa384_key.pub"
            bm.record_before_write(hk)
            bm.record_before_write(hk_pub)
            rc_k, _, err_k = run_cmd(["ssh-keygen", "-q", "-t", "ecdsa", "-b", "384", "-N", "", "-f", str(hk)])
            if rc_k == 0:
                applied_log.append(f"Generated interim P-384 host key: {hk}")
            else:
                print(f"[apply] Warning generating host key: {err_k.strip()}", file=sys.stderr)

    # 4. Non-destructive user SSH key provisioning (P-384 + ML-DSA if supported)
    if shutil.which("ssh-keygen") and not virtual:
        user_ssh = Path.home() / ".ssh"
        user_ssh.mkdir(mode=0o700, parents=True, exist_ok=True)
        p384_key = user_ssh / "id_ecdsa_p384"
        if not p384_key.exists():
            bm.record_before_write(p384_key)
            bm.record_before_write(user_ssh / "id_ecdsa_p384.pub")
            rc_k, _, _ = run_cmd(
                ["ssh-keygen", "-q", "-t", "ecdsa", "-b", "384", "-N", "", "-C", "pqc-interim-p384", "-f", str(p384_key)]
            )
            if rc_k == 0:
                os.chmod(str(p384_key), 0o600)
                applied_log.append(f"Generated interim user key alongside existing keys: {p384_key}")
        for mldsa_type in ("mldsa65", "mldsa44-ed25519"):
            if f"ssh-{mldsa_type}" in set(caps.get("key") or []):
                mk = user_ssh / f"id_{mldsa_type.replace('-', '_')}"
                if not mk.exists():
                    bm.record_before_write(mk)
                    bm.record_before_write(Path(str(mk) + ".pub"))
                    rc_m, _, _ = run_cmd(["ssh-keygen", "-q", "-t", mldsa_type, "-N", "", "-f", str(mk)])
                    if rc_m == 0:
                        os.chmod(str(mk), 0o600)
                        applied_log.append(f"Generated PQC user key: {mk}")

    # 5. Nginx / OpenSSL TLS drop-in snippets
    nginx_dir = resolve_under_root(root, "/etc/nginx")
    nginx_snippet = render_nginx_tls_snippet(has_ossl_35, args.profile)
    openssl_snippet = render_openssl_cnf_snippet(has_ossl_35, args.profile)
    nginx_touched = False
    if nginx_dir.is_dir() and os.access(str(nginx_dir), os.W_OK):
        snip_target = nginx_dir / "snippets" / "pqc-tls.conf"
        bm.record_before_write(snip_target)
        write_text_atomic(snip_target, nginx_snippet, 0o644)
        applied_log.append(f"Wrote Nginx TLS snippet (include in server blocks): {snip_target}")
        nginx_touched = True
    else:
        gen_dir = state_dir / "generated-configs"
        ng_out = gen_dir / "pqc-nginx-tls.conf"
        os_out = gen_dir / "pqc-openssl.cnf"
        bm.record_before_write(ng_out)
        bm.record_before_write(os_out)
        write_text_atomic(ng_out, nginx_snippet, 0o644)
        write_text_atomic(os_out, openssl_snippet, 0o644)
        applied_log.append(f"Wrote ready-to-deploy config snippets: {ng_out}, {os_out}")

    mpath = bm.save_manifest()
    print(f"[apply] Backup manifest saved: {mpath}")
    for line in applied_log:
        print(f"  + {line}")

    # 6. Post-apply syntax validation & automatic rollback on failure
    if not virtual:
        if sshd_touched and shutil.which("sshd"):
            rc, _, err = run_cmd(["sshd", "-t"])
            if rc != 0:
                print(f"[apply] ERROR: sshd -t failed ({err.strip()}); rolling back automatically!", file=sys.stderr)
                rollback_backup(state_dir, bm.backup_id, root)
                return 1
            print("  [ok] sshd -t passed")
        if nginx_touched and shutil.which("nginx"):
            rc, _, err = run_cmd(["nginx", "-t"])
            if rc != 0:
                print(f"[apply] ERROR: nginx -t failed ({err.strip()}); rolling back automatically!", file=sys.stderr)
                rollback_backup(state_dir, bm.backup_id, root)
                return 1
            print("  [ok] nginx -t passed")

    print(f"[apply] Done. Rollback anytime via: python3 {Path(__file__).name} --rollback {bm.backup_id} --root {root} --state-dir {state_dir}")
    return 0


def render_poam_markdown(report: Dict[str, Any]) -> str:
    meta = report["meta"]
    summary = report["summary"]
    lines = [
        "# Post-Quantum Cryptography (PQC) Mitigation Plan & POA&M",
        "",
        f"- **Generated:** `{meta['timestamp']}`",
        f"- **Host Root:** `{meta['root']}`",
        f"- **Profile:** `{meta['profile']}`",
        f"- **NIST Catalog:** schema `{meta['nist_catalog']['schema_version']}`, dataset `{meta['nist_catalog']['dataset_version']}` ({meta['nist_catalog']['record_count']} records)",
        f"- **Summary:** CRITICAL={summary['CRITICAL']}, HIGH={summary['HIGH']}, MEDIUM={summary['MEDIUM']}, INFO={summary['INFO']}, OK={summary['OK']}",
        "",
        "## 1. Findings Requiring Mitigation or Tracking (NSA CSA Action 6)",
        "",
        "| ID | Severity | Category | Title | Target | Remediation |",
        "|---|---|---|---|---|---|",
    ]
    for f in report["findings"]:
        if f["severity"] in ("CRITICAL", "HIGH", "MEDIUM"):
            t = f["target"].replace("|", "\\|")
            r = f["remediation"].replace("|", "\\|")
            ti = f["title"].replace("|", "\\|")
            lines.append(f"| {f['id']} | **{f['severity']}** | {f['category']} | {ti} | `{t}` | {r} |")
    lines.extend(
        [
            "",
            "## 2. Live Residual Weak-Cryptography Detection Commands",
            "",
            "```bash",
            "# Detect TLS handshakes failing to negotiate X25519MLKEM768 / SecP384r1MLKEM1024",
            "openssl s_client -connect target.example.com:443 -tls1_3 </dev/null 2>&1 | grep -E 'Protocol|Temp Key|Negotiated|Peer signature'",
            "",
            "# Capture TLS ClientHello supported groups / server chosen group (requires tshark + privileges)",
            "tshark -i any -f 'tcp port 443' -Y 'tls.handshake.type == 2' -T fields -e ip.src -e tls.handshake.extensions_supported_group",
            "",
            "# Verify negotiated SSH key exchange (look for mlkem768x25519-sha256 or sntrup761)",
            "ssh -vv -o BatchMode=yes user@host true 2>&1 | grep 'kex: algorithm:'",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def print_report(report: Dict[str, Any], plan_only: bool = False) -> None:
    meta = report["meta"]
    summary = report["summary"]
    os_info = meta.get("os", {})
    print("=" * 72)
    print(f"PQC Agent Report | Profile: {meta['profile']} | Root: {meta['root']}")
    print(f"OS: {os_info.get('pretty_name', 'Unknown')} | NIST Catalog: v{meta['nist_catalog']['dataset_version']} (schema {meta['nist_catalog']['schema_version']}, {meta['nist_catalog']['record_count']} records)")
    print(
        f"Counts: CRITICAL={summary['CRITICAL']}  HIGH={summary['HIGH']}  "
        f"MEDIUM={summary['MEDIUM']}  INFO={summary['INFO']}  OK={summary['OK']}"
    )
    print("=" * 72)

    if not plan_only:
        for f in report["findings"]:
            print(f"[{f['severity']:8s}] {f['id']} ({f['category']}): {f['title']}")
            if f["target"]:
                print(f"           Target: {f['target']}")
            if f["detail"]:
                print(f"           Detail: {f['detail']}")
            if f["nist_status"]:
                print(f"           NIST:   {f['nist_status']}")
            if f["severity"] in ("CRITICAL", "HIGH", "MEDIUM"):
                print(f"           Fix:    {f['remediation']}")

    print("\n--- Ordered Remediation Plan ---")
    if not report["recommended_actions"] and summary["CRITICAL"] == 0 and summary["HIGH"] == 0:
        print("No immediate automated remediation actions queued.")
    else:
        for idx, act in enumerate(report["recommended_actions"], 1):
            auto = "AUTO (--apply)" if act["automated_by_apply"] else "MANUAL/UPGRADE"
            print(f"{idx}. [{act['phase']}] ({auto}) {act['summary']}")
            if act["command"]:
                print(f"   $ {act['command']}")
        if summary["CRITICAL"] > 0 or summary["HIGH"] > 0:
            print(
                f"• Run staged hardening with backup/rollback: python3 {Path(__file__).name} --apply --profile {meta['profile']}"
            )
            print("• Generate POA&M for residual items: add `--poam-out poam.md --json-out cbom.json`")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Check systems, sync NIST crypto-transitions catalog, and safely apply/rollback PQC updates."
    )
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Read-only cryptographic inventory & audit (default).")
    mode.add_argument("--sync-nist", action="store_true", help="Fetch latest NIST crypto-status.json and diff changes.")
    mode.add_argument("--plan", action="store_true", help="Show ordered remediation plan without mutating files.")
    mode.add_argument("--apply", action="store_true", help="Execute safe staged remediations with backup & rollback.")
    mode.add_argument("--rollback", nargs="?", const="latest", metavar="BACKUP_ID", help="Restore backup snapshot (default: latest).")
    mode.add_argument("--list-backups", action="store_true", help="List available rollback backups.")

    p.add_argument("--profile", choices=("commercial", "cnsa2"), default="commercial", help="Policy profile (default: commercial).")
    p.add_argument("--catalog-path", help="Override path to NIST crypto-status.json catalog.")
    p.add_argument("--root", default="/", help="Filesystem prefix for scanning & --apply/--rollback (default: /).")
    p.add_argument("--scan-dir", action="append", default=[], help="Workspace directory to scan for CBOM/pairing/ECC issues (repeatable).")
    p.add_argument("--state-dir", help="Directory for backup manifests and generated configs.")
    p.add_argument("--apply-packages", action="store_true", help="With --apply, run non-interactive OS crypto package upgrades if privileged.")
    p.add_argument("--allow-legacy-ssh-fallback", action="store_true", help="Append curve25519-sha256 at tail of SSH KexAlgorithms for legacy hosts.")
    p.add_argument("--probe-tls", action="append", default=[], metavar="HOST:PORT", help="Probe live TLS endpoint via openssl s_client (repeatable).")
    p.add_argument("--json-out", help="Write full JSON CBOM & findings report to path.")
    p.add_argument("--poam-out", help="Write Markdown POA&M mitigation plan to path.")
    p.add_argument("--strict-exit", action="store_true", help="Exit 2 on CRITICAL, 1 on HIGH findings.")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    state_dir = Path(args.state_dir) if args.state_dir else default_state_dir(root)

    if args.sync_nist:
        return cmd_sync_nist(args)
    if args.list_backups:
        return list_backups(state_dir)
    if args.rollback is not None:
        return rollback_backup(state_dir, args.rollback, root)

    catalog = NistCatalog.load(Path(args.catalog_path) if args.catalog_path else None)
    scan_dirs = [Path(s).resolve() for s in args.scan_dir]
    auditor = Auditor(root, args.profile, catalog, scan_dirs, args.probe_tls)
    auditor.run_all()
    report = auditor.build_report()

    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.poam_out:
        poam_p = Path(args.poam_out)
        poam_p.parent.mkdir(parents=True, exist_ok=True)
        poam_p.write_text(render_poam_markdown(report), encoding="utf-8")

    if args.apply:
        return apply_remediations(args, auditor)

    print_report(report, plan_only=args.plan)

    if args.strict_exit:
        if report["summary"]["CRITICAL"] > 0:
            return 2
        if report["summary"]["HIGH"] > 0:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
