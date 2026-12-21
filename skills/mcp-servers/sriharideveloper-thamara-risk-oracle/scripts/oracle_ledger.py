"""Play #1: Public Ex-Ante Hash-Chained Risk Oracle Ledger + OpenTimestamps Proof Generator.

Commits calibrated multi-horizon forecasts from the live Thamara API (`https://thamara.onrender.com`)
with deterministic SHA-256 chaining *before* future market bars exist, anchors immutable batch commits
to Bitcoin via OpenTimestamps (`ots`), and scores matured horizons against causal EWMA (`lambda=0.94`).

Usage:
    python scripts/oracle_ledger.py
    python scripts/oracle_ledger.py --offline path/to/bars.json --no-ots
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import statistics
import sys
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _common import (  # noqa: E402
    HORIZONS,
    ROOT,
    TAUS,
    brier_skill,
    build_client,
    canonical_json,
    causal_ewma_vol,
    ewma_dd_prob,
    ewma_quantiles,
    fetch_alpaca_crypto_bars,
    pinball_crps,
    sha256_bytes,
    sha256_file,
    stamp_and_upgrade_ots,
    utc_now_iso,
    verify_hash_chain,
)
from thamara import ThamaraClient  # noqa: E402

DEFAULT_SYMBOLS = ("BTC/USD", "ETH/USD")


def load_jsonl(path: str) -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def score_matured_forecasts(records: List[Dict[str, Any]], bars: Dict[str, List[list]]) -> Dict[str, Any]:
    """Score matured h1, h4, h16, h64 predictions against actual future bars."""
    idx_map = {s: {r[0]: i for i, r in enumerate(rows)} for s, rows in bars.items()}
    metrics: Dict[str, Any] = {"n_total": len(records), "horizons": {}}

    for h_steps in HORIZONS:
        h_key = f"h{h_steps}"
        crps_th, crps_ew = [], []
        hits_th = {f"{t:.2f}": [] for t in TAUS}
        hits_ew = {f"{t:.2f}": [] for t in TAUS}
        brier_th_2, brier_ew_2, dd2_obs = [], [], []
        brier_th_5, brier_ew_5, dd5_obs = [], [], []

        for rec in records:
            s, asof = rec["symbol"], rec["asof"]
            rows = bars.get(s)
            if not rows:
                continue
            i = idx_map.get(s, {}).get(asof)
            if i is None or i + h_steps >= len(rows):
                continue
            h_th = rec.get("thamara", {}).get("horizons", {}).get(h_key)
            h_ew = rec.get("ewma", {}).get("horizons", {}).get(h_key)
            if not h_th or not h_ew:
                continue

            c0 = float(rows[i][2])
            y = math.log(max(float(rows[i + h_steps][2]), 1e-12) / max(c0, 1e-12))
            q_th, q_ew = h_th["quantiles"], h_ew["quantiles"]
            crps_th.append(pinball_crps(q_th, y, h_steps))
            crps_ew.append(pinball_crps(q_ew, y, h_steps))

            for t in TAUS:
                tk = f"{t:.2f}"
                hits_th[tk].append(1.0 if y <= float(q_th[tk]) else 0.0)
                hits_ew[tk].append(1.0 if y <= float(q_ew[tk]) else 0.0)

            min_c = min(float(rows[j][2]) for j in range(i + 1, i + h_steps + 1))
            dd = min_c / c0 - 1.0
            o2 = 1.0 if dd <= -0.02 else 0.0
            o5 = 1.0 if dd <= -0.05 else 0.0
            p_th_2 = float(h_th["p_drawdown"]["0.02"])
            p_ew_2 = float(h_ew["p_drawdown"]["0.02"])
            p_th_5 = float(h_th["p_drawdown"]["0.05"])
            p_ew_5 = float(h_ew["p_drawdown"]["0.05"])
            brier_th_2.append((p_th_2 - o2) ** 2)
            brier_ew_2.append((p_ew_2 - o2) ** 2)
            dd2_obs.append(o2)
            brier_th_5.append((p_th_5 - o5) ** 2)
            brier_ew_5.append((p_ew_5 - o5) ** 2)
            dd5_obs.append(o5)

        if not crps_th:
            metrics["horizons"][h_key] = {"n": 0}
            continue

        mace_th = sum(abs(statistics.fmean(hits_th[f"{t:.2f}"]) - t) for t in TAUS) / len(TAUS)
        mace_ew = sum(abs(statistics.fmean(hits_ew[f"{t:.2f}"]) - t) for t in TAUS) / len(TAUS)
        cov90_th = statistics.fmean(hits_th["0.95"]) - statistics.fmean(hits_th["0.05"])
        cov90_ew = statistics.fmean(hits_ew["0.95"]) - statistics.fmean(hits_ew["0.05"])
        mean_crps_th = statistics.fmean(crps_th)
        mean_crps_ew = statistics.fmean(crps_ew)
        b2_th = statistics.fmean(brier_th_2)
        b2_ew = statistics.fmean(brier_ew_2)
        b5_th = statistics.fmean(brier_th_5)
        b5_ew = statistics.fmean(brier_ew_5)
        metrics["horizons"][h_key] = {
            "n": len(crps_th),
            "thamara_crps": round(mean_crps_th, 7),
            "ewma_crps": round(mean_crps_ew, 7),
            "crps_improvement_pct": round((1.0 - mean_crps_th / max(mean_crps_ew, 1e-12)) * 100.0, 3),
            "thamara_mace": round(mace_th, 5),
            "ewma_mace": round(mace_ew, 5),
            "thamara_cov90": round(cov90_th, 4),
            "ewma_cov90": round(cov90_ew, 4),
            "dd2_base_rate": round(statistics.fmean(dd2_obs), 4),
            "thamara_dd2_brier": round(b2_th, 6),
            "ewma_dd2_brier": round(b2_ew, 6),
            "thamara_dd2_skill": brier_skill(b2_th, dd2_obs),
            "dd5_base_rate": round(statistics.fmean(dd5_obs), 4),
            "thamara_dd5_brier": round(b5_th, 6),
            "ewma_dd5_brier": round(b5_ew, 6),
        }
    return metrics


def append_live_forecast(
    ledger_path: str,
    records: List[Dict[str, Any]],
    client: ThamaraClient,
    symbol: str,
    rows: List[list],
) -> Optional[Dict[str, Any]]:
    """Log one new ex-ante forecast for the latest closed bar if not yet committed."""
    asof = rows[-1][0]
    if any(r.get("symbol") == symbol and r.get("asof") == asof for r in records):
        return None
    window = rows[-512:]
    closes = [float(r[2]) for r in window]
    vols = [float(r[3]) if len(r) > 3 else 1.0 for r in window]

    fc = client.forecast(symbol=symbol, kind="spot1h", closes=closes, volumes=vols)
    verified_raw = ThamaraClient.verify_hash(fc)
    if not verified_raw:
        raise RuntimeError(f"Server forecast_hash verification failed for {symbol} @ {asof}")

    ew = causal_ewma_vol(closes)
    th_horizons = {}
    ew_horizons = {}
    for h_steps in HORIZONS:
        hk = f"h{h_steps}"
        raw_h = fc["horizons"][hk]
        th_horizons[hk] = {
            "quantiles": raw_h["quantiles"],
            "sigma_per_bar": raw_h["sigma_per_bar"],
            "cvar_95": raw_h["cvar_95"],
            "p_drawdown": raw_h["p_drawdown"],
        }
        ew_horizons[hk] = {
            "quantiles": ewma_quantiles(ew, h_steps),
            "p_drawdown": {f"{k:.2f}": ewma_dd_prob(ew, k, h_steps) for k in (0.02, 0.05, 0.10)},
        }

    prev_hash = records[-1]["chain_hash"] if records else "genesis"
    rec: Dict[str, Any] = {
        "ts": utc_now_iso(),
        "symbol": symbol,
        "asof": asof,
        "close": closes[-1],
        "thamara": {
            "model": fc["model"],
            "forecast_hash": fc["forecast_hash"],
            "latency_ms": fc.get("latency_ms"),
            "horizons": th_horizons,
        },
        "thamara_raw_verified": verified_raw,
        "ewma": {
            "vol_per_bar": round(ew, 6),
            "horizons": ew_horizons,
        },
        "prev_hash": prev_hash,
    }
    rec["chain_hash"] = sha256_bytes(canonical_json(rec))
    records.append(rec)
    with open(ledger_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=True) + "\n")
    return rec


def render_oracle_readme(score: Dict[str, Any], records: List[Dict[str, Any]], ots_info: Dict[str, Any]) -> str:
    chain_ok = score.get("chain_ok", False)
    lines = [
        "# Thamara Live Ex-Ante Risk Oracle Ledger (`Play #1`)",
        "",
        f"- **Updated (UTC):** `{score['updated_utc']}`",
        f"- **API Source:** `{score['api_base_url']}` *(zero local weights or private training code)*",
        f"- **Total Hash-Chained Forecasts:** `{score['n_total']}` · **SHA-256 Chain Integrity:** `{'VALID' if chain_ok else 'FAILED'}` (`{score['chain_detail']}`)",
        f"- **OpenTimestamps Proof:** `{ots_info.get('proof_file') or 'latest batch stamped'}` (`upgraded: {ots_info.get('upgraded', 0)}` pending proofs)",
        "",
        "Every hourly forecast is committed and SHA-256 chained here—and stamped onto the Bitcoin blockchain via OpenTimestamps—**before** the 1h, 4h, 16h, and 64h outcome bars exist.",
        "",
    ]
    for h_steps in HORIZONS:
        hk = f"h{h_steps}"
        m = score.get("horizons", {}).get(hk, {"n": 0})
        lines.append(f"## {h_steps}-Hour Horizon (`{hk}`)")
        if not m.get("n"):
            lines.extend(["Waiting for committed forecasts to reach maturity.", ""])
            continue
        lines.extend([
            f"Matured forecasts: **{m['n']}**",
            "",
            "| Metric | Thamara Live API | Causal EWMA (`λ=0.94`) | Better |",
            "|---|---:|---:|---|",
            f"| CRPS / pinball loss (lower is better) | **{m['thamara_crps']:.6f}** | {m['ewma_crps']:.6f} | {'Thamara' if m['thamara_crps'] <= m['ewma_crps'] else 'EWMA'} ({m['crps_improvement_pct']:+.2f}%) |",
            f"| Calibration error MACE (lower is better) | **{m['thamara_mace']:.5f}** | {m['ewma_mace']:.5f} | {'Thamara' if m['thamara_mace'] <= m['ewma_mace'] else 'EWMA'} |",
            f"| 90% interval coverage (ideal `90.0%`) | {m['thamara_cov90']:.1%} | {m['ewma_cov90']:.1%} | — |",
            f"| ≥2% Drawdown Brier (base rate {m['dd2_base_rate']:.1%}) | **{m['thamara_dd2_brier']:.6f}** | {m['ewma_dd2_brier']:.6f} | {'Thamara' if m['thamara_dd2_brier'] <= m['ewma_dd2_brier'] else 'EWMA'} |",
            f"| ≥5% Drawdown Brier (base rate {m['dd5_base_rate']:.1%}) | **{m['thamara_dd5_brier']:.6f}** | {m['ewma_dd5_brier']:.6f} | {'Thamara' if m['thamara_dd5_brier'] <= m['ewma_dd5_brier'] else 'EWMA'} |",
            "",
        ])
    if records:
        lines.extend([
            "## Latest Committed Ex-Ante Records",
            "",
            "| Symbol | As-Of Hour (UTC) | Close | `h64 P(DD≥2%)` | Server `forecast_hash` | Ledger `chain_hash` |",
            "|---|---|---:|---:|---|---|",
        ])
        for r in records[-6:]:
            p2 = r["thamara"]["horizons"]["h64"]["p_drawdown"]["0.02"]
            fh = r["thamara"]["forecast_hash"][:14]
            ch = r["chain_hash"][:14]
            lines.append(f"| {r['symbol']} | `{r['asof']}` | ${r['close']:,.2f} | {p2:.1%} | `{fh}` | `{ch}` |")
        lines.append("")

    lines.extend([
        "## Independent Cryptographic Verification",
        "",
        "```bash",
        "# Verify full SHA-256 chain & deterministic server forecast hashes locally:",
        "python scripts/oracle_ledger.py --verify-only",
        "",
        "# Verify any immutable snapshot against Bitcoin via OpenTimestamps:",
        "ots verify oracle/stamps/<timestamp>_batch.json.ots",
        "```",
        "",
    ])
    return "\n".join(lines)


def run_oracle(
    out_dir: str,
    symbols: tuple[str, ...],
    offline_path: Optional[str] = None,
    base_url: str = "https://thamara.onrender.com",
    client: Optional[ThamaraClient] = None,
    enable_ots: bool = True,
    verify_only: bool = False,
) -> Dict[str, Any]:
    os.makedirs(out_dir, exist_ok=True)
    stamps_dir = os.path.join(out_dir, "stamps")
    os.makedirs(stamps_dir, exist_ok=True)
    ledger_path = os.path.join(out_dir, "forecasts.jsonl")
    records = load_jsonl(ledger_path)

    chain_ok, chain_detail = verify_hash_chain(records)
    if not chain_ok:
        raise RuntimeError(f"Oracle ledger integrity check failed: {chain_detail}")
    if verify_only:
        return {"chain_ok": chain_ok, "chain_detail": chain_detail, "n_total": len(records)}

    bars = json.load(open(offline_path, encoding="utf-8")) if offline_path else fetch_alpaca_crypto_bars(symbols, days=35)
    if client is None:
        client, auth_mode = build_client(base_url=base_url)
    else:
        auth_mode = "injected"

    new_records: List[Dict[str, Any]] = []
    for sym in symbols:
        rows = bars.get(sym) or []
        if len(rows) >= 64:
            rec = append_live_forecast(ledger_path, records, client, sym, rows)
            if rec is not None:
                new_records.append(rec)

    chain_ok, chain_detail = verify_hash_chain(records)
    if not chain_ok:
        raise RuntimeError(f"Post-append oracle chain check failed: {chain_detail}")

    ots_info: Dict[str, Any] = {"enabled": False, "stamped": False, "upgraded": 0}
    if new_records:
        stamp_tag = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
        batch_path = os.path.join(stamps_dir, f"{stamp_tag}_batch.json")
        batch_doc = {
            "batch_utc": utc_now_iso(),
            "n_new": len(new_records),
            "n_total": len(records),
            "head_chain_hash": records[-1]["chain_hash"],
            "ledger_sha256": sha256_file(ledger_path),
            "records": new_records,
        }
        with open(batch_path, "w", encoding="utf-8") as f:
            json.dump(batch_doc, f, indent=2, ensure_ascii=True)
        if enable_ots:
            ots_info = stamp_and_upgrade_ots(batch_path, stamps_dir)
    elif enable_ots and records:
        # Upgrade any existing pending OTS proofs cleanly
        latest_json = sorted((os.path.join(stamps_dir, fn) for fn in os.listdir(stamps_dir) if fn.endswith(".json")), reverse=True)
        if latest_json:
            ots_info = stamp_and_upgrade_ots(latest_json[0], stamps_dir)

    score = score_matured_forecasts(records, bars)
    score["updated_utc"] = utc_now_iso()
    score["api_base_url"] = client.base_url
    score["auth_mode"] = auth_mode
    score["chain_ok"] = chain_ok
    score["chain_detail"] = chain_detail
    score["ots"] = ots_info

    with open(os.path.join(out_dir, "scoreboard.json"), "w", encoding="utf-8") as f:
        json.dump(score, f, indent=2, ensure_ascii=True)
    md = render_oracle_readme(score, records, ots_info)
    with open(os.path.join(out_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write(md)
    return score


def main() -> None:
    ap = argparse.ArgumentParser(description="Ex-ante hash-chained Risk Oracle ledger + OpenTimestamps")
    ap.add_argument("--out", default=os.path.join(ROOT, "oracle"))
    ap.add_argument("--symbols", default=",".join(DEFAULT_SYMBOLS))
    ap.add_argument("--offline", default=None, help="Path to local cached JSON bars for reproducible runs")
    ap.add_argument("--base-url", default=os.environ.get("THAMARA_URL", "https://thamara.onrender.com"))
    ap.add_argument("--no-ots", action="store_true", help="Skip OpenTimestamps CLI stamping")
    ap.add_argument("--verify-only", action="store_true", help="Verify existing hash chain and exit")
    args = ap.parse_args()

    syms = tuple(s.strip() for s in args.symbols.split(",") if s.strip())
    res = run_oracle(
        out_dir=args.out,
        symbols=syms,
        offline_path=args.offline,
        base_url=args.base_url,
        enable_ots=not args.no_ots,
        verify_only=args.verify_only,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
