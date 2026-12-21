"""Shared pure-Python utilities for Thamara public verification ledgers (zero private weights/source)."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import shutil
import statistics
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "sdk"))

from thamara import ThamaraClient  # noqa: E402

TAUS: Tuple[float, ...] = (0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99)
HORIZONS: Tuple[int, ...] = (1, 4, 16, 64)
DD_THRESHOLDS: Tuple[float, ...] = (0.02, 0.05, 0.10)
_NORM = statistics.NormalDist()
_Z_TAUS: Dict[str, float] = {f"{t:.2f}": _NORM.inv_cdf(t) for t in TAUS}


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def canonical_json(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _trial_cache_path() -> str:
    return os.environ.get("THAMARA_KEY_CACHE") or os.path.join(os.path.expanduser("~"), ".thamara", "trial_key")


def _load_cached_trial_key() -> str:
    p = _trial_cache_path()
    try:
        if os.path.exists(p):
            return open(p, encoding="utf-8").read().strip()
    except OSError:
        pass
    return ""


def _save_cached_trial_key(key: str) -> None:
    p = _trial_cache_path()
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(key.strip())
        try:
            os.chmod(p, 0o600)
        except OSError:
            pass
    except OSError:
        pass


def build_client(
    base_url: str = "https://thamara.onrender.com",
    require_key: bool = False,
    min_credits: int = 2,
) -> Tuple[ThamaraClient, str]:
    """Return an authenticated ThamaraClient using THAMARA_API_KEY, cached trial key, or a fresh trial mint."""
    base = (os.environ.get("THAMARA_URL") or base_url).rstrip("/")
    api_key = (os.environ.get("THAMARA_API_KEY") or "").strip()
    if api_key:
        client = ThamaraClient(api_key=api_key, base_url=base, timeout=45.0)
        try:
            rem = int(client.usage().get("credits_remaining", 0))
        except Exception:
            if require_key:
                raise
            rem = 0
        if rem >= min_credits or require_key:
            return client, f"env_key:{rem}"
    if require_key:
        raise RuntimeError("THAMARA_API_KEY environment variable is required.")

    cached = _load_cached_trial_key()
    if cached:
        c_cached = ThamaraClient(api_key=cached, base_url=base, timeout=45.0)
        try:
            rem = int(c_cached.usage().get("credits_remaining", 0))
        except Exception:
            rem = 0
        if rem >= min_credits:
            return c_cached, f"cached_trial:{cached[:12]}:{rem}"

    trial_client = ThamaraClient(api_key=None, base_url=base, timeout=45.0)
    trial = trial_client.mint_trial()
    _save_cached_trial_key(trial["api_key"])
    return trial_client, f"trial:{trial['api_key'][:12]}"


def fetch_alpaca_crypto_bars(
    symbols: Sequence[str] = ("BTC/USD", "ETH/USD"),
    days: int = 35,
    timeframe: str = "1Hour",
) -> Dict[str, List[list]]:
    """Fetch closed public crypto OHLCV bars from Alpaca Markets Data API (zero API key required)."""
    now_utc = dt.datetime.now(dt.timezone.utc)
    start = (now_utc - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:00:00Z")
    out: Dict[str, List[list]] = {s: [] for s in symbols}
    token = ""
    while True:
        q: Dict[str, Any] = {
            "symbols": ",".join(symbols),
            "timeframe": timeframe,
            "start": start,
            "limit": 10000,
        }
        if token:
            q["page_token"] = token
        url = "https://data.alpaca.markets/v1beta3/crypto/us/bars?" + urllib.parse.urlencode(q)
        req = urllib.request.Request(url, headers={"user-agent": "thamara-verifier/1.0"})
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.load(resp)
        for s in symbols:
            for b in data.get("bars", {}).get(s, []):
                ts = b["t"][:13] + ":00" if timeframe == "1Hour" else b["t"][:10]
                out[s].append([ts, float(b["o"]), float(b["c"]), float(b.get("v", 0.0)), float(b.get("l", b["c"]))])
        token = data.get("next_page_token") or ""
        if not token:
            break
    cutoff = now_utc.strftime("%Y-%m-%dT%H:00") if timeframe == "1Hour" else now_utc.strftime("%Y-%m-%d")
    for s in symbols:
        seen = {r[0]: r for r in out[s] if r[0] < cutoff}
        out[s] = [seen[k] for k in sorted(seen)]
    return out


def causal_ewma_vol(closes: Sequence[float], lam: float = 0.94, floor: float = 1e-4) -> float:
    """RiskMetrics causal EWMA per-bar log-return volatility strictly up to closes[-1]."""
    if len(closes) < 3:
        return floor
    r0 = math.log(max(closes[1], 1e-12) / max(closes[0], 1e-12))
    var = max(r0 * r0, floor * floor)
    for i in range(2, len(closes)):
        r = math.log(max(closes[i], 1e-12) / max(closes[i - 1], 1e-12))
        var = lam * var + (1.0 - lam) * (r * r)
    return max(math.sqrt(var), floor)


def ewma_quantiles(sig_bar: float, h: int) -> Dict[str, float]:
    sig = sig_bar * math.sqrt(h)
    return {k: round(sig * z, 6) for k, z in _Z_TAUS.items()}


def ewma_dd_prob(sig_bar: float, threshold: float, h: int) -> float:
    """Classical Gaussian reflection-principle bound: P(min_{1..h} cumret <= -k)."""
    sig = max(sig_bar * math.sqrt(h), 1e-8)
    return round(min(1.0, max(0.0, 2.0 * (1.0 - _NORM.cdf(threshold / sig)))), 6)


def pinball_crps(q_dict: Dict[str, float], realized: float, horizon_steps: int) -> float:
    """9-quantile pinball loss normalized by sqrt(h) (proper CRPS approximation)."""
    tot = 0.0
    for t in TAUS:
        q = float(q_dict[f"{t:.2f}"])
        d = realized - q
        tot += max(t * d, (t - 1.0) * d)
    return (2.0 * tot / len(TAUS)) / math.sqrt(max(horizon_steps, 1))


def brier_skill(brier_model: float, outcomes: Sequence[float]) -> Optional[float]:
    if not outcomes:
        return None
    base = sum(outcomes) / len(outcomes)
    denom = base * (1.0 - base)
    if denom <= 1e-12:
        return None
    return round(1.0 - (brier_model / denom), 6)


def verify_hash_chain(records: Sequence[Dict[str, Any]], check_thamara_hash: bool = True) -> Tuple[bool, str]:
    """Verify full prev_hash -> chain_hash SHA-256 continuity (and optionally forecast_hash)."""
    expected_prev = "genesis"
    for idx, rec in enumerate(records):
        if rec.get("prev_hash") != expected_prev:
            return False, f"row {idx}: prev_hash={rec.get('prev_hash')} != {expected_prev}"
        body = {k: v for k, v in rec.items() if k != "chain_hash"}
        digest = sha256_bytes(canonical_json(body))
        if rec.get("chain_hash") != digest:
            return False, f"row {idx}: chain_hash mismatch"
        if check_thamara_hash and "thamara_raw_verified" in rec and not rec["thamara_raw_verified"]:
            return False, f"row {idx}: thamara forecast_hash failed at record time"
        expected_prev = digest
    return True, f"verified {len(records)} chained records"


def _ots_cmd() -> Optional[List[str]]:
    try:
        import otsclient.ots  # type: ignore  # noqa: F401
        return [sys.executable, "-c", "import sys; from otsclient.ots import main; sys.argv=['ots']+sys.argv[1:]; main()"]
    except (ImportError, OSError, TypeError):
        ots_bin = shutil.which("ots")
        return [ots_bin] if ots_bin else None


def stamp_and_upgrade_ots(target_file: str, stamps_dir: str, max_upgrade: int = 24) -> Dict[str, Any]:
    """Run OpenTimestamps `ots stamp` on target_file and upgrade recent `.ots` proofs cleanly."""
    cmd_prefix = _ots_cmd()
    if not cmd_prefix:
        return {"enabled": False, "reason": "opentimestamps-client not installed", "stamped": False, "upgraded": 0}

    result: Dict[str, Any] = {
        "enabled": True,
        "target": os.path.basename(target_file),
        "stamped": False,
        "proof_file": os.path.basename(target_file + ".ots") if os.path.exists(target_file + ".ots") else None,
        "upgraded": 0,
        "errors": [],
    }
    proof_path = target_file + ".ots"
    if not os.path.exists(proof_path):
        try:
            proc = subprocess.run([*cmd_prefix, "stamp", target_file], capture_output=True, text=True, timeout=45)
            if proc.returncode == 0 and os.path.exists(proof_path):
                result["stamped"] = True
                result["proof_file"] = os.path.basename(proof_path)
            else:
                result["errors"].append((proc.stderr or proc.stdout).strip()[-240:])
        except OSError as exc:
            result["errors"].append(str(exc)[:200])

    # Attempt upgrading recent pending proofs to confirmed Bitcoin block Merkle paths
    if os.path.isdir(stamps_dir):
        ots_files = sorted(
            (os.path.join(stamps_dir, fn) for fn in os.listdir(stamps_dir) if fn.endswith(".ots")),
            reverse=True,
        )[:max_upgrade]
        for p in ots_files:
            try:
                up = subprocess.run([*cmd_prefix, "upgrade", p], capture_output=True, text=True, timeout=30)
                if up.returncode == 0 and "Success" in (up.stdout + up.stderr):
                    result["upgraded"] += 1
            except OSError as exc:
                result["errors"].append(str(exc)[:200])
    return result
