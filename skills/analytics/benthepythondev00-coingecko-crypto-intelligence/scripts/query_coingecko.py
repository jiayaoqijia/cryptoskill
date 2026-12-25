#!/usr/bin/env python3
"""Run the CoinGecko Crypto Intelligence Apify Actor from the CLI.

Standard library only. Prints structured JSON coin rows. Use --dry-run to inspect
the exact Apify request payload, query string and maxTotalChargeUsd cap without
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

ACTOR = "benthepythondev~coingecko-crypto-intelligence"
API_BASE = "https://api.apify.com/v2"
PRICE_PER_RESULT_USD = 0.018
START_PRICE_USD = 0.00005
MAX_RESULTS_LIMIT = 2500
DEFAULT_MAX_RESULTS = 10
MEMORY_MB = 256

VS_CURRENCIES = ("usd", "eur", "gbp", "jpy", "btc", "eth")
ORDER_CHOICES = (
    "market_cap_desc",
    "market_cap_asc",
    "volume_desc",
    "volume_asc",
    "id_asc",
    "id_desc",
)
SORT_CHOICES = (
    "market_cap",
    "market_cap_rank",
    "current_price",
    "total_volume",
    "price_change_percentage_24h",
    "investment_score",
    "symbol",
)
STABLECOIN_SYMBOLS = frozenset({
    "USDT", "USDC", "DAI", "FDUSD", "TUSD", "USDE", "USDS", "PYUSD",
    "BUSD", "FRAX", "USDD", "LUSD", "GUSD", "RLUSD", "EURC", "CRVUSD",
})
SYMBOL_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,30}$")
CATEGORY_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")


def _finite(value, flag: str) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{flag} must be a number") from exc
    if not math.isfinite(num):
        raise ValueError(f"{flag} must be a finite number")
    return num


def parse_symbols(raw: str | None) -> list[str]:
    symbols: list[str] = []
    for part in str(raw or "").split(","):
        item = part.strip().lower()
        if not item:
            continue
        if not SYMBOL_RE.fullmatch(item):
            raise ValueError(f"invalid symbol {item!r}: use letters, digits, dots, underscores or hyphens")
        if item not in symbols:
            symbols.append(item)
    return symbols


def build_payload(args: argparse.Namespace) -> dict:
    vs_currency = str(args.vs_currency or "usd").strip().lower()
    if vs_currency not in VS_CURRENCIES:
        raise ValueError(f"--vs-currency must be one of: {', '.join(VS_CURRENCIES)}")

    order = str(args.order or "market_cap_desc").strip()
    if order not in ORDER_CHOICES:
        raise ValueError(f"--order must be one of: {', '.join(ORDER_CHOICES)}")

    category = str(args.category or "").strip().lower()
    if category and not CATEGORY_RE.fullmatch(category):
        raise ValueError("--category must be a CoinGecko slug (lowercase letters, digits and hyphens)")

    symbols = parse_symbols(args.symbols)

    min_price = _finite(args.min_price, "--min-price")
    max_price = _finite(args.max_price, "--max-price")
    if min_price < 0 or max_price < 0:
        raise ValueError("--min-price and --max-price must be 0 or greater")
    if max_price > 0 and min_price > max_price:
        raise ValueError("--min-price must be less than or equal to --max-price")

    min_market_cap = _finite(args.min_market_cap, "--min-market-cap")
    min_volume = _finite(args.min_volume, "--min-volume")
    if min_market_cap < 0 or min_volume < 0:
        raise ValueError("--min-market-cap and --min-volume must be 0 or greater")

    if args.min_rank < 1 or args.max_rank < 1:
        raise ValueError("--min-rank and --max-rank must be at least 1")
    if args.min_rank > args.max_rank:
        raise ValueError("--min-rank must be less than or equal to --max-rank")

    min_change_24h = _finite(args.min_change_24h, "--min-change-24h")

    if not 1 <= args.max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(f"--max-results must be between 1 and {MAX_RESULTS_LIMIT}")

    return {
        "vsCurrency": vs_currency,
        "order": order,
        "category": category,
        "symbols": symbols,
        "minPrice": min_price,
        "maxPrice": max_price,
        "minMarketCap": min_market_cap,
        "minVolume": min_volume,
        "minRank": args.min_rank,
        "maxRank": args.max_rank,
        "minPriceChange24h": min_change_24h,
        "maxResults": args.max_results,
        "includeInvestmentScore": not bool(args.no_score),
    }


def build_local_filters(args: argparse.Namespace) -> dict:
    min_score = None
    if args.min_score is not None:
        if not 0 <= args.min_score <= 100:
            raise ValueError("--min-score must be between 0 and 100")
        min_score = args.min_score

    max_change_24h = None
    if args.max_change_24h is not None:
        max_change_24h = _finite(args.max_change_24h, "--max-change-24h")

    sort = str(args.sort or "").strip()
    if sort and sort not in SORT_CHOICES:
        raise ValueError(f"--sort must be one of: {', '.join(SORT_CHOICES)}")

    top = None
    if args.top is not None:
        if args.top < 1:
            raise ValueError("--top must be at least 1")
        top = args.top

    return {
        "min_score": min_score,
        "max_change_24h": max_change_24h,
        "exclude_stablecoins": bool(args.exclude_stablecoins),
        "sort": sort or None,
        "desc": bool(args.desc),
        "top": top,
    }


def estimate_cost(payload: dict) -> float:
    return round(payload["maxResults"] * PRICE_PER_RESULT_USD + START_PRICE_USD, 5)


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        val = _finite(max_charge_usd, "--max-charge-usd")
        if val <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(val, 5)
    return estimate_cost(payload)


def request_url(cap: float, timeout: int) -> str:
    if timeout < 10 or timeout > 3600:
        raise ValueError("--timeout must be between 10 and 3600 seconds")
    query = urllib.parse.urlencode({
        "timeout": timeout,
        "memory": MEMORY_MB,
        "maxTotalChargeUsd": f"{cap:.5f}",
    })
    return f"{API_BASE}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"


def is_no_results(rows: list) -> bool:
    return len(rows) == 1 and isinstance(rows[0], dict) and rows[0].get("status") == "no_results"


def _safe_float(value) -> float | None:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def apply_local_filters(rows: list[dict], filters: dict) -> list[dict]:
    if is_no_results(rows):
        return list(rows)
    out: list[dict] = []
    min_score = filters.get("min_score")
    max_change = filters.get("max_change_24h")
    exclude_stablecoins = bool(filters.get("exclude_stablecoins"))

    for row in rows:
        if exclude_stablecoins and str(row.get("symbol") or "").upper() in STABLECOIN_SYMBOLS:
            continue
        if min_score is not None:
            score = _safe_float(row.get("investment_score"))
            if score is None or score < min_score:
                continue
        if max_change is not None:
            change = _safe_float(row.get("price_change_percentage_24h"))
            if change is None or change > max_change:
                continue
        out.append(row)

    sort_field = filters.get("sort")
    desc = bool(filters.get("desc"))
    if sort_field:
        if sort_field == "symbol":
            out.sort(key=lambda r: str(r.get("symbol") or "").upper(), reverse=desc)
        else:
            present = []
            missing = []
            for row in out:
                val = _safe_float(row.get(sort_field))
                if val is None:
                    missing.append(row)
                else:
                    present.append((val, row))
            present.sort(key=lambda pair: pair[0], reverse=desc)
            out = [row for _, row in present] + missing

    top = filters.get("top")
    if top is not None:
        out = out[:top]
    return out


def resolve_token(cli_token: str | None) -> str:
    if cli_token:
        return cli_token.strip()
    env_token = os.environ.get("APIFY_TOKEN", "").strip()
    if env_token:
        return env_token
    auth_file = pathlib.Path.home() / ".apify" / "auth.json"
    if auth_file.is_file():
        try:
            data = json.loads(auth_file.read_text(encoding="utf-8"))
            tok = str(data.get("token") or "").strip()
            if tok:
                return tok
        except (OSError, json.JSONDecodeError):
            pass
    raise RuntimeError(
        "Missing Apify token: export APIFY_TOKEN, pass --token, or sign in with `apify login`."
    )


def call_actor(url: str, payload: dict, token: str, timeout: int) -> list[dict]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "coingecko-crypto-intelligence-skill/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 15) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:400]
        raise RuntimeError(f"Apify API returned HTTP {exc.code}: {detail}") from exc
    if not isinstance(data, list):
        raise RuntimeError(f"Unexpected Apify response shape: expected list, got {type(data).__name__}")
    return data


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Query live CoinGecko cryptocurrency data via the CoinGecko Crypto Intelligence Apify Actor."
    )
    p.add_argument("--vs-currency", default="usd", choices=VS_CURRENCIES, help="Target quote currency (default: usd)")
    p.add_argument("--order", default="market_cap_desc", choices=ORDER_CHOICES, help="CoinGecko sort order")
    p.add_argument("--category", default="", help="Optional CoinGecko category slug (e.g. layer-1)")
    p.add_argument("--symbols", default="", help="Comma-separated ticker symbols (e.g. btc,eth,sol)")
    p.add_argument("--min-price", type=float, default=0, help="Minimum coin price (default: 0)")
    p.add_argument("--max-price", type=float, default=0, help="Maximum coin price; 0 = unlimited (default: 0)")
    p.add_argument("--min-market-cap", type=float, default=0, help="Minimum market cap (default: 0)")
    p.add_argument("--min-volume", type=float, default=0, help="Minimum 24h trading volume (default: 0)")
    p.add_argument("--min-rank", type=int, default=1, help="Minimum market-cap rank (default: 1)")
    p.add_argument("--max-rank", type=int, default=999999, help="Maximum market-cap rank (default: 999999)")
    p.add_argument("--min-change-24h", type=float, default=-999999, help="Minimum 24h price change %%")
    p.add_argument("--max-results", type=int, default=DEFAULT_MAX_RESULTS, help="Max coins to return (1-2500, default: 10)")
    p.add_argument("--no-score", action="store_true", help="Omit investment_score from output rows")

    # Local post-processing filters (zero extra Apify cost)
    p.add_argument("--min-score", type=int, default=None, help="Local filter: minimum investment_score (0-100)")
    p.add_argument("--max-change-24h", type=float, default=None, help="Local filter: maximum 24h price change %%")
    p.add_argument("--exclude-stablecoins", action="store_true", help="Local filter: drop major USD/EUR stablecoins")
    p.add_argument("--sort", default="", help=f"Local sort field ({', '.join(SORT_CHOICES)})")
    p.add_argument("--desc", action="store_true", help="Sort descending when --sort is set")
    p.add_argument("--top", type=int, default=None, help="Local cap: keep only first N rows after filtering/sorting")

    # Execution controls
    p.add_argument("--max-charge-usd", type=float, default=None, help="Override maxTotalChargeUsd query parameter")
    p.add_argument("--timeout", type=int, default=300, help="Apify synchronous timeout in seconds (default: 300)")
    p.add_argument("--token", default=None, help="Apify API token (defaults to APIFY_TOKEN env var)")
    p.add_argument("--dry-run", action="store_true", help="Print request payload and cost cap without calling Apify")
    p.add_argument("--output", default=None, help="Optional path to write JSON output")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload = build_payload(args)
        local_filters = build_local_filters(args)
        estimated = estimate_cost(payload)
        cap = cost_cap(payload, args.max_charge_usd)
        url = request_url(cap, args.timeout)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        summary = {
            "dry_run": True,
            "actor": ACTOR,
            "url": url,
            "memory_mb": MEMORY_MB,
            "estimated_cost_usd": estimated,
            "max_total_charge_usd": cap,
            "body": payload,
            "local_filters": local_filters,
        }
        print(json.dumps(summary, indent=2))
        return 0

    try:
        token = resolve_token(args.token)
        rows = call_actor(url, payload, token, args.timeout)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if is_no_results(rows):
        print("note: Actor returned no_results sentinel row (0 matching coins or upstream rate limit).", file=sys.stderr)
        final_rows = rows
    else:
        final_rows = apply_local_filters(rows, local_filters)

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
