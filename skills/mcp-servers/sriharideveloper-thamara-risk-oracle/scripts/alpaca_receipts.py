"""Play #5: Daily Read-Only Alpaca Broker Receipts Ledger + OpenTimestamps Proof Generator.

Strictly read-only (HTTP GET only against Alpaca Trading API). Strips account numbers/UUIDs
before publishing to the public verification ledger:
  - broker/equity_ledger.jsonl : SHA-256 hash-chained daily equity & performance snapshots
  - broker/fills.jsonl         : Deduplicated Alpaca server-timestamped fill receipts
  - broker/summary.json        : Portfolio NAV, cumulative return, Sharpe, max drawdown, positions
  - broker/stamps/*.json(.ots) : Immutable snapshots anchored to Bitcoin via OpenTimestamps
  - broker/README.md           : Human-readable public performance & audit receipt table

Usage:
    python scripts/alpaca_receipts.py
    python scripts/alpaca_receipts.py --fixture-dir path/to/alpaca_json_dir --no-ots
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from _common import (  # noqa: E402
    ROOT,
    canonical_json,
    sha256_bytes,
    sha256_file,
    stamp_and_upgrade_ots,
    utc_now_iso,
    verify_hash_chain,
)


def _alpaca_get(endpoint: str, key: str, secret: str, path: str) -> Any:
    url = endpoint.rstrip("/") + path
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "APCA-API-KEY-ID": key,
            "APCA-API-SECRET-KEY": secret,
            "user-agent": "thamara-broker-verifier/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        raise RuntimeError(f"Alpaca GET {path} failed ({exc.code}): {body[:300]}") from None


def fetch_read_only_alpaca(endpoint: str, key: str, secret: str) -> Dict[str, Any]:
    account = _alpaca_get(endpoint, key, secret, "/v2/account")
    positions = _alpaca_get(endpoint, key, secret, "/v2/positions")
    orders = _alpaca_get(endpoint, key, secret, "/v2/orders?status=closed&limit=100&direction=desc")
    history = _alpaca_get(endpoint, key, secret, "/v2/account/portfolio/history?period=1M&timeframe=1D")
    return {"account": account, "positions": positions, "orders": orders, "history": history}


def _load_fixture_dir(fixture_dir: str) -> Dict[str, Any]:
    return {
        "account": json.load(open(os.path.join(fixture_dir, "account.json"), encoding="utf-8")),
        "positions": json.load(open(os.path.join(fixture_dir, "positions.json"), encoding="utf-8")),
        "orders": json.load(open(os.path.join(fixture_dir, "orders.json"), encoding="utf-8")),
        "history": json.load(open(os.path.join(fixture_dir, "history.json"), encoding="utf-8")),
    }


def _sanitize_account(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Extract only public financial telemetry — strictly strip PII/account identifiers."""
    eq = float(raw.get("equity") or 0.0)
    last_eq = float(raw.get("last_equity") or eq or 1.0)
    cash = float(raw.get("cash") or 0.0)
    return {
        "status": str(raw.get("status", "")),
        "currency": str(raw.get("currency", "USD")),
        "equity": round(eq, 2),
        "last_equity": round(last_eq, 2),
        "daily_return_pct": round(((eq - last_eq) / max(last_eq, 1e-9)) * 100.0, 4),
        "cash": round(cash, 2),
        "cash_weight_pct": round((cash / max(eq, 1e-9)) * 100.0, 2),
        "long_market_value": round(float(raw.get("long_market_value") or 0.0), 2),
        "short_market_value": round(float(raw.get("short_market_value") or 0.0), 2),
        "buying_power": round(float(raw.get("buying_power") or 0.0), 2),
        "trading_blocked": bool(raw.get("trading_blocked", False)),
        "account_blocked": bool(raw.get("account_blocked", False)),
    }


def _sanitize_positions(raw: List[Dict[str, Any]], equity: float) -> List[Dict[str, Any]]:
    out = []
    for p in raw:
        mv = float(p.get("market_value") or 0.0)
        out.append({
            "symbol": str(p["symbol"]),
            "side": str(p.get("side", "long")),
            "qty": float(p.get("qty") or 0.0),
            "market_value": round(mv, 2),
            "weight_pct": round((mv / max(equity, 1e-9)) * 100.0, 2),
            "avg_entry_price": round(float(p.get("avg_entry_price") or 0.0), 4),
            "current_price": round(float(p.get("current_price") or 0.0), 4),
            "unrealized_pl": round(float(p.get("unrealized_pl") or 0.0), 2),
            "unrealized_plpc": round(float(p.get("unrealized_plpc") or 0.0) * 100.0, 3),
        })
    return sorted(out, key=lambda r: abs(r["market_value"]), reverse=True)


def _sanitize_fills(raw_orders: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    fills = []
    for o in raw_orders:
        if o.get("status") != "filled":
            continue
        qty = float(o.get("filled_qty") or 0.0)
        px = float(o.get("filled_avg_price") or 0.0)
        fills.append({
            "order_id": str(o["id"]),
            "client_order_id": str(o.get("client_order_id") or ""),
            "symbol": str(o["symbol"]),
            "side": str(o["side"]),
            "type": str(o.get("type", "market")),
            "time_in_force": str(o.get("time_in_force", "day")),
            "filled_at": str(o.get("filled_at") or o.get("updated_at") or ""),
            "filled_qty": qty,
            "filled_avg_price": round(px, 4),
            "notional": round(qty * px, 2),
        })
    return sorted(fills, key=lambda r: (r["filled_at"], r["order_id"]))


def _history_stats(history: Dict[str, Any]) -> Dict[str, Any]:
    ts_list = history.get("timestamp") or []
    raw_eq = history.get("equity") or []
    pts = [
        (int(ts), float(e))
        for ts, e in zip(ts_list, raw_eq)
        if e is not None and float(e) > 10.0
    ]
    eq_list = [e for _, e in pts]
    if len(eq_list) < 2:
        return {"n_days": len(eq_list), "cum_return_pct": 0.0, "max_drawdown_pct": 0.0, "sharpe_1m": None, "series": []}
    base = eq_list[0]
    cum_ret = ((eq_list[-1] / base) - 1.0) * 100.0
    rets = [eq_list[i] / eq_list[i - 1] - 1.0 for i in range(1, len(eq_list)) if eq_list[i - 1] > 0]
    peak, mdd = eq_list[0], 0.0
    for e in eq_list:
        peak = max(peak, e)
        if peak > 0:
            mdd = max(mdd, 1.0 - e / peak)
    sharpe = None
    if len(rets) >= 3:
        sd = statistics.stdev(rets)
        if sd > 1e-12:
            sharpe = round((statistics.fmean(rets) / sd) * math.sqrt(252.0), 3)
    ann_vol = round(statistics.stdev(rets) * math.sqrt(252.0) * 100.0, 2) if len(rets) >= 2 else None
    series = [
        {
            "date": dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).strftime("%Y-%m-%d"),
            "equity": round(e, 2),
        }
        for ts, e in pts
    ]
    return {
        "n_days": len(eq_list),
        "start_equity": round(base, 2),
        "end_equity": round(eq_list[-1], 2),
        "cum_return_pct": round(cum_ret, 3),
        "max_drawdown_pct": round(mdd * 100.0, 3),
        "ann_vol_pct": ann_vol,
        "sharpe_1m": sharpe,
        "series": series,
    }


def _load_jsonl(path: str) -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def render_broker_readme(summary: Dict[str, Any], fills: List[Dict[str, Any]], ots_info: Dict[str, Any]) -> str:
    acc = summary["account"]
    hist = summary["history"]
    lines = [
        "# Thamara Live Read-Only Alpaca Broker Receipts (`Play #5`)",
        "",
        f"- **Updated (UTC):** `{summary['updated_utc']}`",
        f"- **Broker Feed:** `{summary['broker_environment']}` *(strict HTTP `GET`-only receipts; all PII & account numbers stripped)*",
        f"- **NAV / Equity:** `${acc['equity']:,.2f}` (`{acc['daily_return_pct']:+.2f}%` today) · **Cash Reserve:** `{acc['cash_weight_pct']:.1f}%` (`${acc['cash']:,.2f}`)",
        f"- **Trailing 1M Broker History:** `{hist['cum_return_pct']:+.2f}%` return · Max DD `{hist['max_drawdown_pct']:.2f}%` · Sharpe `{hist['sharpe_1m']}`",
        f"- **Chain Integrity:** `{'VALID' if summary['chain_ok'] else 'FAILED'}` (`{summary['chain_detail']}`) · **OpenTimestamps:** `{ots_info.get('proof_file') or 'daily receipt stamped'}` (`upgraded: {ots_info.get('upgraded', 0)}`)",
        "",
    ]
    if summary["positions"]:
        lines.extend([
            "## Current Open Positions",
            "",
            "| Symbol | Qty | Weight | Market Value | Unrealized P&L |",
            "|---|---:|---:|---:|---:|",
        ])
        for p in summary["positions"]:
            lines.append(
                f"| {p['symbol']} | {p['qty']:g} | {p['weight_pct']:.1f}% | ${p['market_value']:,.2f} | "
                f"${p['unrealized_pl']:+,.2f} ({p['unrealized_plpc']:+.2f}%) |"
            )
        lines.append("")
    if fills:
        lines.extend([
            "## Recent Broker-Confirmed Fill Receipts",
            "",
            "| Filled At (UTC) | Symbol | Side | Qty | Avg Fill Price | Notional | Alpaca Order ID |",
            "|---|---|---|---:|---:|---:|---|",
        ])
        for fl in fills[-15:][::-1]:
            lines.append(
                f"| `{fl['filled_at']}` | {fl['symbol']} | {fl['side']} | {fl['filled_qty']:g} | "
                f"${fl['filled_avg_price']:,.4f} | ${fl['notional']:,.2f} | `{fl['order_id'][:14]}` |"
            )
        lines.append("")
    lines.extend([
        "## Independent Verification",
        "",
        "```bash",
        "python scripts/alpaca_receipts.py --verify-only",
        "ots verify broker/stamps/<YYYY-MM-DD>_receipt.json.ots",
        "```",
        "",
    ])
    return "\n".join(lines)


def run_receipts(
    out_dir: str,
    fixture_dir: Optional[str] = None,
    enable_ots: bool = True,
    verify_only: bool = False,
) -> Dict[str, Any]:
    os.makedirs(out_dir, exist_ok=True)
    stamps_dir = os.path.join(out_dir, "stamps")
    os.makedirs(stamps_dir, exist_ok=True)
    equity_path = os.path.join(out_dir, "equity_ledger.jsonl")
    fills_path = os.path.join(out_dir, "fills.jsonl")

    ledger = _load_jsonl(equity_path)
    chain_ok, chain_detail = verify_hash_chain(ledger, check_thamara_hash=False)
    if not chain_ok:
        raise RuntimeError(f"Broker equity chain check failed: {chain_detail}")
    if verify_only:
        return {"chain_ok": chain_ok, "chain_detail": chain_detail, "n_snapshots": len(ledger)}

    if fixture_dir:
        raw = _load_fixture_dir(fixture_dir)
        env_label = "alpaca_paper_fixture"
    else:
        endpoint = os.environ.get("ALPACA_ENDPOINT", "https://paper-api.alpaca.markets").strip()
        key = (os.environ.get("ALPACA_READ_KEY") or os.environ.get("ALPACA_KEY") or "").strip()
        secret = (os.environ.get("ALPACA_READ_SECRET") or os.environ.get("ALPACA_SECRET") or "").strip()
        if not key or not secret:
            raise RuntimeError("Missing ALPACA_READ_KEY/ALPACA_READ_SECRET (or ALPACA_KEY/ALPACA_SECRET) environment variables.")
        raw = fetch_read_only_alpaca(endpoint, key, secret)
        env_label = "alpaca_live" if "api.alpaca.markets" in endpoint and "paper" not in endpoint else "alpaca_paper"

    acc = _sanitize_account(raw["account"])
    positions = _sanitize_positions(raw["positions"], acc["equity"])
    new_fills = _sanitize_fills(raw["orders"])
    hist = _history_stats(raw["history"])

    # Merge deduplicated closed fills by Alpaca server order_id
    existing_fills = _load_jsonl(fills_path)
    seen_ids = {r["order_id"]: r for r in existing_fills}
    added_fills = 0
    for fl in new_fills:
        if fl["order_id"] not in seen_ids:
            seen_ids[fl["order_id"]] = fl
            added_fills += 1
    merged_fills = sorted(seen_ids.values(), key=lambda r: (r["filled_at"], r["order_id"]))
    if added_fills > 0 or not os.path.exists(fills_path):
        with open(fills_path, "w", encoding="utf-8") as f:
            for fl in merged_fills:
                f.write(json.dumps(fl, ensure_ascii=True) + "\n")

    today_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    fills_digest = sha256_bytes(canonical_json(merged_fills))
    prev_entry = ledger[-1] if ledger else None
    same_day_unchanged = (
        prev_entry is not None
        and prev_entry.get("date_utc") == today_utc
        and prev_entry.get("account", {}).get("equity") == acc["equity"]
        and prev_entry.get("fills_sha256") == fills_digest
    )

    added_snapshot = None
    if not same_day_unchanged:
        snap = {
            "ts": utc_now_iso(),
            "date_utc": today_utc,
            "broker_environment": env_label,
            "account": acc,
            "positions": positions,
            "n_total_fills": len(merged_fills),
            "fills_sha256": fills_digest,
            "prev_hash": prev_entry["chain_hash"] if prev_entry else "genesis",
        }
        snap["chain_hash"] = sha256_bytes(canonical_json(snap))
        ledger.append(snap)
        with open(equity_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(snap, ensure_ascii=True) + "\n")
        added_snapshot = snap

    chain_ok, chain_detail = verify_hash_chain(ledger, check_thamara_hash=False)
    if not chain_ok:
        raise RuntimeError(f"Post-append broker chain check failed: {chain_detail}")

    ots_info: Dict[str, Any] = {"enabled": False, "stamped": False, "upgraded": 0}
    if added_snapshot is not None:
        receipt_path = os.path.join(stamps_dir, f"{today_utc}_receipt.json")
        if os.path.exists(receipt_path):
            tag = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H%M%SZ")
            receipt_path = os.path.join(stamps_dir, f"{tag}_receipt.json")
        receipt_doc = {
            "receipt_utc": utc_now_iso(),
            "broker_environment": env_label,
            "snapshot": added_snapshot,
            "equity_ledger_sha256": sha256_file(equity_path),
            "fills_sha256": fills_digest,
        }
        with open(receipt_path, "w", encoding="utf-8") as f:
            json.dump(receipt_doc, f, indent=2, ensure_ascii=True)
        if enable_ots:
            ots_info = stamp_and_upgrade_ots(receipt_path, stamps_dir)
    elif enable_ots and ledger:
        latest_r = sorted((os.path.join(stamps_dir, fn) for fn in os.listdir(stamps_dir) if fn.endswith(".json")), reverse=True)
        if latest_r:
            ots_info = stamp_and_upgrade_ots(latest_r[0], stamps_dir)

    summary = {
        "updated_utc": utc_now_iso(),
        "broker_environment": env_label,
        "account": acc,
        "positions": positions,
        "n_total_fills": len(merged_fills),
        "added_fills": added_fills,
        "n_equity_snapshots": len(ledger),
        "history": hist,
        "chain_ok": chain_ok,
        "chain_detail": chain_detail,
        "ots": ots_info,
    }
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=True)
    with open(os.path.join(out_dir, "README.md"), "w", encoding="utf-8") as f:
        f.write(render_broker_readme(summary, merged_fills, ots_info))
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description="Daily read-only Alpaca broker receipts ledger + OpenTimestamps")
    ap.add_argument("--out", default=os.path.join(ROOT, "broker"))
    ap.add_argument("--fixture-dir", default=None, help="Directory with account/positions/orders/history JSON for tests")
    ap.add_argument("--no-ots", action="store_true", help="Skip OpenTimestamps CLI stamping")
    ap.add_argument("--verify-only", action="store_true", help="Verify existing broker equity chain and exit")
    args = ap.parse_args()

    res = run_receipts(
        out_dir=args.out,
        fixture_dir=args.fixture_dir,
        enable_ots=not args.no_ots,
        verify_only=args.verify_only,
    )
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
