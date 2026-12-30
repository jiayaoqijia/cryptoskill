#!/usr/bin/env python3
"""Run the Crypto Intelligence Apify Actor from the CLI.

Standard library only. Prints structured JSON rows. Use --dry-run to inspect the
exact Apify request payload, query string and maxTotalChargeUsd cap without
making a paid call.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

ACTOR = "benthepythondev~crypto-intelligence"
API_BASE = "https://api.apify.com/v2"
DEFAULT_MAX_RESULTS = 10
MAX_RESULTS_LIMIT = 500
DEFAULT_MEMORY_MBYTES = 256
MEMORY_MIN_MBYTES = 256
MEMORY_MAX_MBYTES = 1024

MODE_CHOICES = (
    "prices",
    "markets",
    "coin_details",
    "historical",
    "trending",
    "categories",
)
ORDER_CHOICES = (
    "market_cap_desc",
    "market_cap_asc",
    "volume_desc",
    "volume_asc",
    "id_asc",
    "id_desc",
)
SORT_CHOICES = (
    "symbol",
    "market_cap",
    "market_cap_rank",
    "current_price",
    "total_volume",
    "price_change_percentage_24h",
)
STABLECOIN_SYMBOLS = frozenset({
    "USDT", "USDC", "DAI", "FDUSD", "TUSD", "USDE", "USDS", "PYUSD",
    "BUSD", "FRAX", "USDD", "LUSD", "GUSD", "RLUSD", "EURC", "CRVUSD",
})
COIN_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,80}$")
CURRENCY_RE = re.compile(r"^[a-z0-9]{2,12}$")
CATEGORY_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")

# Live Apify pricing records checked on 2026-12-29 (public Store API).
# Free-tier rates are used for cost caps, which keeps the cap safe on paid plans.
PRICING_RECORDS = (
    {
        "effective_since": "2026-08-02T08:39:49.000Z",
        "item_usd": 0.001,
        "start_usd": 0.00005,
    },
    {
        "effective_since": "2027-01-01T00:00:00.000Z",
        "item_usd": 0.0035,
        "start_usd": 0.005,
    },
)
PRICING_SUMMARY = (
    "Through 2026-12-31 Free rates are $0.001 per result plus $0.00005 Actor Start "
    "per started GB. From 2027-01-01 Free rates are $0.0035 per result plus $0.005 "
    "Actor Start per started GB. Caps use Free rates and are passed as maxTotalChargeUsd. "
    "Local filters run after the paid call and do not lower the cost."
)


def _finite(value, flag: str) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{flag} must be a number") from exc
    if not math.isfinite(num):
        raise ValueError(f"{flag} must be a finite number")
    return num


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def active_pricing(now: datetime | None = None) -> dict:
    current = now or datetime.now(timezone.utc)
    active = [
        record for record in PRICING_RECORDS
        if parse_ts(record["effective_since"]) <= current
    ]
    return active[-1] if active else PRICING_RECORDS[0]


def pricing_date(as_of: str | None) -> datetime | None:
    if not as_of:
        return None
    try:
        day = datetime.strptime(as_of, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("--as-of must be a YYYY-MM-DD date") from exc
    return day.replace(tzinfo=timezone.utc)


def parse_coins(raw: str | None) -> list[str]:
    coins: list[str] = []
    for part in str(raw or "").split(","):
        item = part.strip().lower()
        if not item:
            continue
        if not COIN_ID_RE.fullmatch(item):
            raise ValueError(f"invalid coin id {item!r}: use lowercase letters, digits, dots, underscores or hyphens")
        if item not in coins:
            coins.append(item)
    return coins


def parse_currencies(raw: str | None, flag: str) -> list[str]:
    currencies: list[str] = []
    for part in str(raw or "").split(","):
        item = part.strip().lower()
        if not item:
            continue
        if not CURRENCY_RE.fullmatch(item):
            raise ValueError(f"invalid currency {item!r} in {flag}")
        if item not in currencies:
            currencies.append(item)
    return currencies


def build_payload(args: argparse.Namespace) -> dict:
    mode = str(args.mode or "markets").strip().lower()
    if mode not in MODE_CHOICES:
        raise ValueError(f"--mode must be one of: {', '.join(MODE_CHOICES)}")

    coins = parse_coins(args.coins) or ["bitcoin", "ethereum"]
    if len(coins) > 50:
        raise ValueError("--coins accepts at most 50 coin ids")

    vs_currency = str(args.vs_currency or "usd").strip().lower()
    if not CURRENCY_RE.fullmatch(vs_currency):
        raise ValueError("--vs-currency must be a currency code such as usd or eur")

    vs_currencies = parse_currencies(args.vs_currencies, "--vs-currencies") or ["usd"]

    category = str(args.category or "").strip().lower()
    if category and not CATEGORY_RE.fullmatch(category):
        raise ValueError("--category must be a CoinGecko slug (lowercase letters, digits and hyphens)")

    order = str(args.order or "market_cap_desc").strip()
    if order not in ORDER_CHOICES:
        raise ValueError(f"--order must be one of: {', '.join(ORDER_CHOICES)}")

    if not 1 <= args.days <= 365:
        raise ValueError("--days must be between 1 and 365")

    if not 1 <= args.max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(f"--max-results must be between 1 and {MAX_RESULTS_LIMIT}")

    return {
        "mode": mode,
        "coinIds": coins,
        "vsCurrency": vs_currency,
        "vsCurrencies": vs_currencies,
        "category": category,
        "order": order,
        "days": args.days,
        "includeDetails": not bool(args.no_details),
        "maxResults": args.max_results,
    }


def estimate_rows(payload: dict) -> int:
    mode = payload["mode"]
    if mode == "prices":
        return len(payload["coinIds"])
    if mode == "markets":
        return payload["maxResults"]
    if mode == "coin_details":
        return len(payload["coinIds"])
    if mode == "historical":
        return 1
    if mode == "trending":
        return 15
    return payload["maxResults"]


def estimate_cost(payload: dict, memory_mb: int = DEFAULT_MEMORY_MBYTES,
                  now: datetime | None = None) -> float:
    record = active_pricing(now)
    rows = max(1, estimate_rows(payload))
    start_events = max(1, math.ceil(memory_mb / 1024))
    return round(
        rows * record["item_usd"] + start_events * record["start_usd"], 5
    )


def cost_cap(payload: dict, max_charge_usd: float | None,
             memory_mb: int = DEFAULT_MEMORY_MBYTES,
             now: datetime | None = None) -> float:
    if max_charge_usd is not None:
        val = _finite(max_charge_usd, "--max-charge-usd")
        if val <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(val, 5)
    return estimate_cost(payload, memory_mb, now)


def request_url(cap: float, timeout: int, memory_mb: int) -> str:
    if timeout < 10 or timeout > 300:
        raise ValueError("--timeout must be between 10 and 300 seconds")
    if not MEMORY_MIN_MBYTES <= memory_mb <= MEMORY_MAX_MBYTES:
        raise ValueError(
            f"--memory-mbytes must be between {MEMORY_MIN_MBYTES} and {MEMORY_MAX_MBYTES}"
        )
    query = urllib.parse.urlencode({
        "timeout": timeout,
        "memory": memory_mb,
        "maxTotalChargeUsd": f"{cap:.5f}",
    })
    return f"{API_BASE}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"


def build_local_filters(args: argparse.Namespace) -> dict:
    def opt_float(value, flag):
        if value is None:
            return None
        return _finite(value, flag)

    min_price = opt_float(args.min_price, "--min-price")
    max_price = opt_float(args.max_price, "--max-price")
    min_market_cap = opt_float(args.min_market_cap, "--min-market-cap")
    max_market_cap = opt_float(args.max_market_cap, "--max-market-cap")
    min_volume = opt_float(args.min_volume, "--min-volume")
    min_change = opt_float(args.min_change_24h, "--min-change-24h")
    max_change = opt_float(args.max_change_24h, "--max-change-24h")

    for name, value in (
        ("--min-price", min_price), ("--max-price", max_price),
        ("--min-market-cap", min_market_cap), ("--max-market-cap", max_market_cap),
        ("--min-volume", min_volume),
    ):
        if value is not None and value < 0:
            raise ValueError(f"{name} must be 0 or greater")
    if min_price is not None and max_price is not None and min_price > max_price:
        raise ValueError("--min-price must be less than or equal to --max-price")
    if (min_market_cap is not None and max_market_cap is not None
            and min_market_cap > max_market_cap):
        raise ValueError("--min-market-cap must be less than or equal to --max-market-cap")
    if min_change is not None and max_change is not None and min_change > max_change:
        raise ValueError("--min-change-24h must be less than or equal to --max-change-24h")

    if args.min_rank < 1 or args.max_rank < 1:
        raise ValueError("--min-rank and --max-rank must be at least 1")
    if args.min_rank > args.max_rank:
        raise ValueError("--min-rank must be less than or equal to --max-rank")

    sort_field = str(args.sort or "").strip()
    if sort_field and sort_field not in SORT_CHOICES:
        raise ValueError(f"--sort must be one of: {', '.join(SORT_CHOICES)}")

    top = args.top
    if top is not None and top < 1:
        raise ValueError("--top must be at least 1")

    return {
        "min_price": min_price,
        "max_price": max_price,
        "min_market_cap": min_market_cap,
        "max_market_cap": max_market_cap,
        "min_volume": min_volume,
        "min_rank": args.min_rank,
        "max_rank": args.max_rank,
        "min_change_24h": min_change,
        "max_change_24h": max_change,
        "exclude_stablecoins": bool(args.exclude_stablecoins),
        "sort": sort_field or None,
        "desc": bool(args.desc),
        "top": top,
    }


def is_no_results(rows: list) -> bool:
    return (
        len(rows) == 1
        and isinstance(rows[0], dict)
        and rows[0].get("status") == "no_results"
    )


def _safe_float(value) -> float | None:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _volume(row: dict) -> float | None:
    value = row.get("total_volume")
    if value is None:
        value = row.get("volume_24h")
    return _safe_float(value)


def local_filters(rows: list[dict], *, min_price=None, max_price=None,
                  min_market_cap=None, max_market_cap=None, min_volume=None,
                  min_rank=1, max_rank=999999, min_change_24h=None,
                  max_change_24h=None, exclude_stablecoins=False,
                  sort="", desc=False, top=None) -> list[dict]:
    if is_no_results(rows):
        return list(rows)

    out: list[dict] = []
    for row in rows:
        if exclude_stablecoins and str(row.get("symbol") or "").upper() in STABLECOIN_SYMBOLS:
            continue
        price = _safe_float(row.get("current_price"))
        if min_price is not None and (price is None or price < min_price):
            continue
        if max_price is not None and (price is None or price > max_price):
            continue
        market_cap = _safe_float(row.get("market_cap"))
        if min_market_cap is not None and (market_cap is None or market_cap < min_market_cap):
            continue
        if max_market_cap is not None and (market_cap is None or market_cap > max_market_cap):
            continue
        volume = _volume(row)
        if min_volume is not None and (volume is None or volume < min_volume):
            continue
        rank = _safe_float(row.get("market_cap_rank"))
        if min_rank > 1 or max_rank < 999999:
            if rank is None or rank < min_rank or rank > max_rank:
                continue
        change = _safe_float(row.get("price_change_percentage_24h"))
        if min_change_24h is not None and (change is None or change < min_change_24h):
            continue
        if max_change_24h is not None and (change is None or change > max_change_24h):
            continue
        out.append(row)

    if sort:
        if sort == "symbol":
            out.sort(key=lambda r: str(r.get("symbol") or "").upper(), reverse=desc)
        else:
            present, missing = [], []
            for row in out:
                val = _safe_float(row.get(sort))
                if val is None:
                    missing.append(row)
                else:
                    present.append((val, row))
            present.sort(key=lambda pair: pair[0], reverse=desc)
            out = [row for _, row in present] + missing

    if top is not None:
        out = out[:top]
    return out


def call_actor(url: str, payload: dict, token: str, timeout: int) -> list[dict]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "crypto-intelligence-skill/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 15) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:400]
        raise RuntimeError(f"Apify API returned HTTP {exc.code}: {detail}") from exc
    if not isinstance(data, list):
        raise RuntimeError(
            f"Unexpected Apify response shape: expected list, got {type(data).__name__}"
        )
    return data


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Query live CoinGecko crypto market data via the Crypto Intelligence Apify Actor."
    )
    p.add_argument("--mode", default="markets", choices=MODE_CHOICES,
                   help="Actor mode (default: markets)")
    p.add_argument("--coins", default="bitcoin,ethereum",
                   help="Comma-separated CoinGecko coin ids for prices, coin_details and historical")
    p.add_argument("--vs-currency", default="usd",
                   help="Single quote currency for markets and historical (default: usd)")
    p.add_argument("--vs-currencies", default="usd",
                   help="Comma-separated quote currencies for prices mode (default: usd)")
    p.add_argument("--category", default="",
                   help="Optional CoinGecko category slug for markets mode (e.g. layer-1)")
    p.add_argument("--order", default="market_cap_desc", choices=ORDER_CHOICES,
                   help="Sort order for markets mode (default: market_cap_desc)")
    p.add_argument("--days", type=int, default=7,
                   help="Days of history for historical mode, 1 to 365 (default: 7)")
    p.add_argument("--no-details", action="store_true",
                   help="Set includeDetails false in prices mode")
    p.add_argument("--max-results", type=int, default=DEFAULT_MAX_RESULTS,
                   help=f"Max rows for markets and categories, 1 to {MAX_RESULTS_LIMIT} (default: {DEFAULT_MAX_RESULTS})")

    # Local post-processing filters (run after the paid call, zero extra Apify cost)
    p.add_argument("--min-price", type=float, default=None, help="Local filter: minimum current_price")
    p.add_argument("--max-price", type=float, default=None, help="Local filter: maximum current_price")
    p.add_argument("--min-market-cap", type=float, default=None, help="Local filter: minimum market_cap")
    p.add_argument("--max-market-cap", type=float, default=None, help="Local filter: maximum market_cap")
    p.add_argument("--min-volume", type=float, default=None, help="Local filter: minimum 24h volume")
    p.add_argument("--min-rank", type=int, default=1, help="Local filter: minimum market_cap_rank")
    p.add_argument("--max-rank", type=int, default=999999, help="Local filter: maximum market_cap_rank")
    p.add_argument("--min-change-24h", type=float, default=None, help="Local filter: minimum 24h change %%")
    p.add_argument("--max-change-24h", type=float, default=None, help="Local filter: maximum 24h change %%")
    p.add_argument("--exclude-stablecoins", action="store_true",
                   help="Local filter: drop major USD/EUR stablecoin symbols")
    p.add_argument("--sort", default="", help=f"Local sort field ({', '.join(SORT_CHOICES)})")
    p.add_argument("--desc", action="store_true", help="Sort descending when --sort is set")
    p.add_argument("--top", type=int, default=None, help="Local cap: keep only first N rows")

    # Execution controls
    p.add_argument("--max-charge-usd", type=float, default=None,
                   help="Override maxTotalChargeUsd query parameter")
    p.add_argument("--memory-mbytes", type=int, default=DEFAULT_MEMORY_MBYTES,
                   help=f"Actor memory in MB, {MEMORY_MIN_MBYTES} to {MEMORY_MAX_MBYTES} (default: {DEFAULT_MEMORY_MBYTES})")
    p.add_argument("--timeout", type=int, default=300,
                   help="Apify synchronous timeout in seconds, 10 to 300 (default: 300)")
    p.add_argument("--as-of", default=None,
                   help="YYYY-MM-DD date used to pick the pricing record (default: today UTC)")
    p.add_argument("--dry-run", action="store_true",
                   help="Print request payload and cost cap without calling Apify")
    p.add_argument("--output", default=None, help="Optional path to write JSON output")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload = build_payload(args)
        filters = build_local_filters(args)
        now = pricing_date(args.as_of)
        record = active_pricing(now)
        estimated = estimate_cost(payload, args.memory_mbytes, now)
        cap = cost_cap(payload, args.max_charge_usd, args.memory_mbytes, now)
        url = request_url(cap, args.timeout, args.memory_mbytes)
        start_events = max(1, math.ceil(args.memory_mbytes / 1024))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        summary = {
            "dry_run": True,
            "actor": ACTOR,
            "url": url,
            "memory_mb": args.memory_mbytes,
            "start_events": start_events,
            "estimated_rows": estimate_rows(payload),
            "estimated_cost_usd": estimated,
            "max_total_charge_usd": cap,
            "pricing_effective_since": record["effective_since"],
            "as_of": args.as_of or datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "unit_prices_usd": {"item": record["item_usd"], "start": record["start_usd"]},
            "body": payload,
            "local_filters": filters,
            "note": PRICING_SUMMARY,
        }
        print(json.dumps(summary, indent=2))
        return 0

    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token:
        print("error: set APIFY_TOKEN to run the Actor (dry runs need no token)", file=sys.stderr)
        return 2

    try:
        rows = call_actor(url, payload, token, args.timeout)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if is_no_results(rows):
        print(
            "note: Actor returned the no_results sentinel row (zero matches or upstream error).",
            file=sys.stderr,
        )
        final_rows = rows
    else:
        final_rows = local_filters(rows, **filters)

    text = json.dumps(final_rows, indent=2) + "\n"
    if args.output:
        out_path = pathlib.Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"wrote {len(final_rows)} rows to {out_path}", file=sys.stderr)
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
