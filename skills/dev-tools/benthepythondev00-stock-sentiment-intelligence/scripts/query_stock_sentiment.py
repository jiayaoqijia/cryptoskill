#!/usr/bin/env python3
"""Run the Stock Sentiment Intelligence Apify Actor and filter its rows locally.

Standard library only. The Actor reads the public ApeWisdom API
(`https://apewisdom.io/api/v1.0/filter/{filter}`) and returns one flat JSON row
per Reddit-trending stock or crypto ticker. Use --dry-run to see the exact
request, worst-case row count and charge cap without making a paid call. Local
filters and --output run after the Actor returns rows and do not add cost.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ACTOR = "benthepythondev~stock-sentiment-intelligence"
API_BASE = "https://api.apify.com/v2"
# Live pricing checked 2026-12-29: PAY_PER_EVENT since 2026-12-17T21:29:08.000Z.
# The Apify Free plan pays $0.004 per saved dataset row and $0.005 per Actor
# Start event. The start event is charged once per GB of Actor memory (minimum
# one); the default run memory is 512 MB, so a run bills one start event.
# shortcut: fixed Free-plan rates and observed output rules, refresh when live pricing or the Actor changes.
PRICE_PER_RESULT_USD = 0.004
START_PRICE_USD = 0.005
CAP_BUFFER_USD = 0.001
MIN_RESULTS = 1
MAX_RESULTS_LIMIT = 500
DEFAULT_MAX_RESULTS = 10
MEMORY_MBYTES = 512
START_EVENTS = 1
CRYPTO_EXTRA_ROWS = 20
MODES = ("trending", "specific_tickers", "multi_source")
SCHEMA_FILTER_TYPES = (
    "all-stocks",
    "all-crypto",
    "wallstreetbets",
    "stocks",
    "investing",
    "cryptocurrency",
    "pennystocks",
    "options",
    "daytrading",
    "robinhood",
    "stockmarket",
)
# The Actor code accepts these two subreddit filters through the API even
# though the input schema dropdown lists only the 11 values above.
EXTRA_SOURCE_FILTERS = ("satoshistreetbets", "spacs")
KNOWN_SOURCES = SCHEMA_FILTER_TYPES + EXTRA_SOURCE_FILTERS
DEFAULT_SOURCES = ("wallstreetbets", "stocks", "investing")
DEFAULT_FILTER_TYPE = "all-stocks"
SIGNALS = (
    "STRONG_BULLISH",
    "BULLISH",
    "NEUTRAL",
    "BEARISH",
    "STRONG_BEARISH",
    "NOT_FOUND",
)
SORT_OPTIONS = (
    "source",
    "ticker",
    "rank-asc",
    "mentions-desc",
    "mentions-change-desc",
    "engagement-desc",
)


def normalize_tickers(values) -> list[str]:
    tickers: list[str] = []
    for value in values or []:
        for part in str(value).split(","):
            ticker = part.strip().upper()
            if ticker:
                tickers.append(ticker)
    if not tickers:
        raise ValueError("--tickers must list at least one ticker symbol, for example NVDA or BTC.X")
    return tickers


def normalize_sources(values) -> list[str]:
    sources: list[str] = []
    for value in values or []:
        for part in str(value).split(","):
            source = part.strip()
            if source:
                if source not in KNOWN_SOURCES:
                    raise ValueError(
                        f"unknown source {source!r}; valid sources: {', '.join(KNOWN_SOURCES)}"
                    )
                sources.append(source)
    if not sources:
        raise ValueError("--sources must list at least one subreddit filter")
    return sources


def validate_max_results(value) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError("--max-results must be an integer")
    if not MIN_RESULTS <= value <= MAX_RESULTS_LIMIT:
        raise ValueError(
            f"--max-results must be between {MIN_RESULTS} and {MAX_RESULTS_LIMIT}; "
            "the Actor input schema accepts 1 to 500"
        )
    return int(value)


def build_payload(args: argparse.Namespace) -> dict:
    mode = str(getattr(args, "mode", "trending") or "trending").strip()
    if mode not in MODES:
        raise ValueError(f"--mode must be one of: {', '.join(MODES)}")
    if mode == "trending":
        filter_type = str(getattr(args, "filter_type", None) or DEFAULT_FILTER_TYPE).strip()
        if filter_type not in KNOWN_SOURCES:
            raise ValueError(
                f"unknown --filter-type {filter_type!r}; valid values: {', '.join(KNOWN_SOURCES)}"
            )
        max_results = validate_max_results(getattr(args, "max_results", DEFAULT_MAX_RESULTS))
        return {
            "mode": "trending",
            "filterType": filter_type,
            "maxResults": max_results,
            "includeCrypto": bool(getattr(args, "include_crypto", False)),
        }
    if mode == "specific_tickers":
        return {
            "mode": "specific_tickers",
            "tickers": normalize_tickers(getattr(args, "tickers", None)),
        }
    raw_sources = getattr(args, "sources", None)
    sources = normalize_sources(raw_sources if raw_sources else list(DEFAULT_SOURCES))
    max_results = validate_max_results(getattr(args, "max_results", DEFAULT_MAX_RESULTS))
    return {
        "mode": "multi_source",
        "sources": sources,
        "maxResults": max_results,
    }


def effective_rows(payload: dict) -> int:
    """Worst-case number of dataset rows the Actor can push for this payload."""
    mode = payload["mode"]
    max_results = int(payload.get("maxResults", DEFAULT_MAX_RESULTS))
    if mode == "trending":
        rows = max_results
        # The Actor appends up to 20 all-crypto rows after the stock rows when
        # includeCrypto is true and filterType is all-stocks, ignoring maxResults.
        if payload.get("includeCrypto") and payload.get("filterType") == "all-stocks":
            rows += CRYPTO_EXTRA_ROWS
        return rows
    if mode == "specific_tickers":
        # One row per ticker: a sentiment row when found, a NOT_FOUND row when not.
        return len(payload["tickers"])
    sources = payload.get("sources") or []
    if not sources:
        return 1
    per_source = max_results // len(sources)
    if per_source <= 0:
        # No source returns rows, so the Actor saves one no_results sentinel row.
        return 1
    return len(sources) * per_source


def estimate_cost(payload: dict) -> float:
    estimate = effective_rows(payload) * PRICE_PER_RESULT_USD
    estimate += START_EVENTS * START_PRICE_USD
    return round(estimate, 5)


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        if not math.isfinite(max_charge_usd) or max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    return round(estimate_cost(payload) + CAP_BUFFER_USD, 5)


def parse_signals(value) -> tuple[str, ...] | None:
    if value is None:
        return None
    if isinstance(value, str):
        parts = [part.strip().upper() for part in value.split(",") if part.strip()]
    else:
        parts = [str(part).strip().upper() for part in value if str(part).strip()]
    if not parts:
        raise ValueError("--signal must name at least one signal")
    for part in parts:
        if part not in SIGNALS:
            raise ValueError(f"unknown signal {part!r}; valid signals: {', '.join(SIGNALS)}")
    return tuple(dict.fromkeys(parts))


def is_sentiment_row(row) -> bool:
    if not isinstance(row, dict):
        return False
    return bool(str(row.get("ticker") or "").strip()
                or str(row.get("status") or "").strip())


def _number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def local_filters(
    rows: list,
    signals=None,
    exclude_not_found: bool = False,
    min_mentions: int | None = None,
    min_upvotes: int | None = None,
    min_mentions_change: float | None = None,
    source: str | None = None,
    tickers=None,
    dedupe_by_ticker: bool = False,
    sort: str = "source",
    top: int | None = None,
) -> list:
    if sort not in SORT_OPTIONS:
        raise ValueError(f"sort must be one of: {', '.join(SORT_OPTIONS)}")
    allowed_signals = parse_signals(signals)
    if min_mentions is not None and min_mentions < 0:
        raise ValueError("--min-mentions must be at least 0")
    if min_upvotes is not None and min_upvotes < 0:
        raise ValueError("--min-upvotes must be at least 0")
    source_filter = None
    if source is not None:
        source_filter = str(source).strip().casefold()
        if not source_filter:
            raise ValueError("--source must not be empty")
    ticker_filter = None
    if tickers is not None:
        ticker_filter = set(normalize_tickers(tickers))
    if top is not None and top < 1:
        raise ValueError("--top must be at least 1")

    kept = []
    seen_tickers: set[str] = set()
    for row in rows:
        if not is_sentiment_row(row):
            continue
        signal = str(row.get("sentiment_signal") or "").upper()
        if allowed_signals is not None and signal not in allowed_signals:
            continue
        if exclude_not_found and (signal == "NOT_FOUND" or row.get("source") == "not_found"):
            continue
        mentions = _number(row.get("mentions_24h"))
        if min_mentions is not None and (mentions is None or mentions < min_mentions):
            continue
        upvotes = _number(row.get("upvotes_24h"))
        if min_upvotes is not None and (upvotes is None or upvotes < min_upvotes):
            continue
        change = _number(row.get("mention_change_pct"))
        if min_mentions_change is not None and (change is None or change < min_mentions_change):
            continue
        if source_filter is not None:
            if str(row.get("source") or "").strip().casefold() != source_filter:
                continue
        if ticker_filter is not None:
            ticker = str(row.get("ticker") or "").strip().upper()
            if ticker not in ticker_filter:
                continue
        if dedupe_by_ticker:
            ticker = str(row.get("ticker") or "").strip().upper()
            if ticker:
                if ticker in seen_tickers:
                    continue
                seen_tickers.add(ticker)
        kept.append(row)

    if sort == "ticker":
        kept.sort(key=lambda row: (
            not bool(row.get("ticker")),
            str(row.get("ticker") or "").casefold(),
        ))
    elif sort == "rank-asc":
        kept.sort(key=lambda row: str(row.get("ticker") or ""))
        kept.sort(key=lambda row: (
            _number(row.get("rank")) is None,
            _number(row.get("rank")) if _number(row.get("rank")) is not None else 0.0,
        ))
    elif sort == "mentions-desc":
        kept.sort(key=lambda row: str(row.get("ticker") or ""))
        kept.sort(key=lambda row: (
            _number(row.get("mentions_24h")) is None,
            -(_number(row.get("mentions_24h")) or 0.0),
        ))
    elif sort == "mentions-change-desc":
        kept.sort(key=lambda row: str(row.get("ticker") or ""))
        kept.sort(key=lambda row: (
            _number(row.get("mention_change_pct")) is None,
            -(_number(row.get("mention_change_pct")) or 0.0),
        ))
    elif sort == "engagement-desc":
        kept.sort(key=lambda row: str(row.get("ticker") or ""))
        kept.sort(key=lambda row: (
            _number(row.get("engagement_ratio")) is None,
            -(_number(row.get("engagement_ratio")) or 0.0),
        ))
    if top is not None:
        kept = kept[:top]
    return kept


def run_request(
    payload: dict,
    cap: float,
    timeout: int,
    token: str,
    base: str = API_BASE,
) -> list:
    query = urllib.parse.urlencode({
        "timeout": timeout,
        "maxTotalChargeUsd": cap,
        "memory": MEMORY_MBYTES,
    })
    url = f"{base}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "stock-sentiment-intelligence-skill/1.0",
            "X-IE-Probe": "1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"Apify API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify API request failed: {exc.reason}") from exc
    data = json.loads(body) if body.strip() else []
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected Apify response: {body[:400]}")
    return data


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=(
            "Run the Stock Sentiment Intelligence Apify Actor and print the "
            "returned Reddit stock and crypto sentiment rows as JSON."
        ),
        epilog=(
            "Cost checked live 2026-12-29: pay per event since 2026-12-17. On "
            "the Apify Free plan each saved row costs $0.004 and each Actor "
            "Start event costs $0.005; the default 512 MB run memory bills one "
            "start event. A 10-row trending run costs $0.045. includeCrypto on "
            "the all-stocks filter adds up to 20 crypto rows beyond maxResults. "
            "specific_tickers saves one row per ticker (found or NOT_FOUND) and "
            "ignores maxResults. multi_source saves maxResults // len(sources) "
            "rows per source and one no_results sentinel row when none are "
            "pushed. Local filters run after the paid call and do not add cost."
        ),
    )
    p.add_argument("--mode", choices=MODES, default="trending",
                   help="trending (default), specific_tickers or multi_source.")
    p.add_argument("--filter-type", default=DEFAULT_FILTER_TYPE,
                   help="Source filter for trending mode (default all-stocks).")
    p.add_argument("--tickers", nargs="+", default=None,
                   help="Ticker symbols for specific_tickers mode, e.g. NVDA TSLA or BTC.X.")
    p.add_argument("--sources", nargs="+", default=None,
                   help="Subreddit filters for multi_source mode (default wallstreetbets stocks investing).")
    p.add_argument("--max-results", type=int, default=DEFAULT_MAX_RESULTS,
                   help="Maximum rows requested (1-500, default 10).")
    p.add_argument("--include-crypto", action="store_true",
                   help="Trending mode with filterType all-stocks: also append up to 20 all-crypto rows.")
    p.add_argument("--signal", default=None,
                   help="Local filter: comma-separated signals, e.g. STRONG_BULLISH,BULLISH.")
    p.add_argument("--exclude-not-found", action="store_true",
                   help="Local filter: drop NOT_FOUND ticker rows.")
    p.add_argument("--min-mentions", type=int, default=None,
                   help="Local filter: keep rows with mentions_24h at or above this value.")
    p.add_argument("--min-upvotes", type=int, default=None,
                   help="Local filter: keep rows with upvotes_24h at or above this value.")
    p.add_argument("--min-mentions-change", type=float, default=None,
                   help="Local filter: keep rows with mention_change_pct at or above this value.")
    p.add_argument("--source", default=None,
                   help="Local filter: keep rows whose source equals this value, e.g. wallstreetbets.")
    p.add_argument("--ticker", nargs="+", dest="ticker_filter", default=None,
                   help="Local filter: keep only these ticker symbols.")
    p.add_argument("--dedupe-by-ticker", action="store_true",
                   help="Local filter: drop duplicate rows that share the same ticker.")
    p.add_argument("--sort", choices=SORT_OPTIONS, default="source",
                   help="Order of returned rows after local filters (default source order).")
    p.add_argument("--top", type=int, default=None,
                   help="Return at most this many rows after sorting.")
    p.add_argument("--max-charge-usd", type=float, default=None,
                   help="Explicit maxTotalChargeUsd cap; overrides the computed cap.")
    p.add_argument("--timeout", type=int, default=300,
                   help="Apify run timeout in seconds (default 300).")
    p.add_argument("--output", default=None,
                   help="Write the filtered JSON rows to this file instead of stdout.")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the request, cost estimate and cap without making a call.")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    try:
        payload = build_payload(args)
        if args.timeout < 1:
            raise ValueError("--timeout must be at least 1")
        estimate = estimate_cost(payload)
        cap = cost_cap(payload, args.max_charge_usd)
        buffer_usd = 0 if args.max_charge_usd is not None else CAP_BUFFER_USD
        local_filters(
            [],
            signals=args.signal,
            exclude_not_found=args.exclude_not_found,
            min_mentions=args.min_mentions,
            min_upvotes=args.min_upvotes,
            min_mentions_change=args.min_mentions_change,
            source=args.source,
            tickers=args.ticker_filter,
            dedupe_by_ticker=args.dedupe_by_ticker,
            sort=args.sort,
            top=args.top,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    filters = {
        "signals": args.signal,
        "exclude_not_found": bool(args.exclude_not_found),
        "min_mentions": args.min_mentions,
        "min_upvotes": args.min_upvotes,
        "min_mentions_change": args.min_mentions_change,
        "source": args.source,
        "tickers": args.ticker_filter,
        "dedupe_by_ticker": bool(args.dedupe_by_ticker),
        "sort": args.sort,
        "top": args.top,
    }
    if args.dry_run:
        out = {
            "dry_run": True,
            "actor": ACTOR,
            "mode": payload["mode"],
            "body": payload,
            "max_billable_rows": effective_rows(payload),
            "memory_mbytes": MEMORY_MBYTES,
            "start_events": START_EVENTS,
            "estimated_cost_usd": estimate,
            "max_total_charge_usd": cap,
            "cap_buffer_usd": buffer_usd,
            "local_filters": filters,
            "note": (
                "$0.004 per saved row plus $0.005 per start event on the Free plan; "
                "includeCrypto adds up to 20 all-crypto rows beyond maxResults when "
                "filterType is all-stocks; specific_tickers saves one row per ticker "
                "(found or NOT_FOUND) and ignores maxResults; multi_source saves "
                "maxResults // len(sources) rows per source and a no_results sentinel "
                "row when none are pushed; local filters do not reduce the charge."
            ),
        }
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    token = os.environ.get("APIFY_TOKEN", "").strip()
    if not token:
        print("error: set APIFY_TOKEN", file=sys.stderr)
        return 2
    try:
        raw_rows = run_request(payload, cap, args.timeout, token)
        rows = local_filters(
            raw_rows,
            signals=args.signal,
            exclude_not_found=args.exclude_not_found,
            min_mentions=args.min_mentions,
            min_upvotes=args.min_upvotes,
            min_mentions_change=args.min_mentions_change,
            source=args.source,
            tickers=args.ticker_filter,
            dedupe_by_ticker=args.dedupe_by_ticker,
            sort=args.sort,
            top=args.top,
        )
    except (ValueError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text = json.dumps(rows, indent=2, ensure_ascii=False)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        print(f"Wrote {len(rows)} rows to {args.output}", file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
