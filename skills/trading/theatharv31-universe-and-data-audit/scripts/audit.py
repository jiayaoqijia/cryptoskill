#!/usr/bin/env python3
"""Point-in-time universe (survivorship) and bar-data integrity checks.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only. Timestamps: ISO 8601 with an offset, or
{"epoch": <int>, "unit": "s"|"ms"|"us"|"ns"}.

"universe": {
  "sample_start": <ts>, "sample_end": <ts>,
  "listings": {"AAA": {"listed": <ts>, "delisted": <ts> | null}},
  "trades": [{"id": "t1", "asset": "AAA", "entry_time": <ts>, "exit_time": <ts>, "pnl": 12.5}]
}
    A trade must lie inside its asset's tradeable window [listed, delisted).
    Reports trades outside it or on unknown assets, how many assets that
    existed during the sample were delisted before sample_end, how many of
    those were ever traded, and the share of P&L from assets still listed at
    the end. A universe in which nothing ever delisted is a red flag for
    survivorship bias: it usually means the list was built after the fact.

"bars": {
  "bar_seconds": 3600, "anchor": <ts, optional, default epoch>,   # continuous trading
  -- or --
  "calendar": [<bar open>, ...],     # trading in sessions: every bar open time the
                                     # venue's calendar expects (no nights, weekends,
                                     # holidays; half days and DST already applied)
  "series": {"AAA": [{"time": <bar open>, "open": 1, "high": 1, "low": 1, "close": 1, "volume": 0}]},
  "outlier_mad_k": 10,               # optional: flag |r - median| > k * MAD of close-to-close returns
  "stale_run": 6                     # optional: flag runs of >= this many identical closes
}
    Per series: expected vs present bars between the first and last bar,
    missing bar times (gaps), duplicates, bars off the grid, OHLC
    inconsistencies, non-positive prices, zero-volume bars, stale runs and
    return outliers. Returns across a gap are not computed. With a calendar,
    "missing" and "off_grid" are judged against the calendar, and the return
    from one session's last bar to the next session's first bar is included
    (it contains the overnight move).
"""

from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone

_UNIT_NS = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_SEC = 1_000_000_000
_LIST_LIMIT = 20


def parse_ts(value, field: str) -> int:
    if isinstance(value, dict):
        if set(value) != {"epoch", "unit"}:
            raise ValueError(f"{field}: epoch object needs exactly 'epoch' and 'unit'")
        epoch, unit = value["epoch"], value["unit"]
        if isinstance(epoch, bool) or not isinstance(epoch, int) or unit not in _UNIT_NS:
            raise ValueError(f"{field}: epoch must be an integer and unit one of {sorted(_UNIT_NS)}")
        return epoch * _UNIT_NS[unit]
    if isinstance(value, str):
        text = value[:-1] + "+00:00" if value.endswith(("Z", "z")) else value
        try:
            dt = datetime.fromisoformat(text)
        except ValueError as exc:
            raise ValueError(f"{field}: not ISO 8601: {value!r}") from exc
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise ValueError(f"{field}: timestamp {value!r} has no UTC offset")
        d = dt - _EPOCH
        return (d.days * 86_400 + d.seconds) * _SEC + d.microseconds * 1_000
    raise ValueError(f"{field}: expected ISO string with offset or epoch object")


def iso(ns: int) -> str:
    seconds, rem = divmod(ns, _SEC)
    text = datetime.fromtimestamp(seconds, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    if rem:
        text += f".{rem:09d}".rstrip("0")
    return text + "Z"


def _finite(x, field: str) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        raise ValueError(f"{field} must be a finite number")
    return float(x)


def _capped(items):
    return {"count": len(items), "first": items[:_LIST_LIMIT]}


def universe_section(sec: dict) -> dict:
    start = parse_ts(sec.get("sample_start"), "universe.sample_start")
    end = parse_ts(sec.get("sample_end"), "universe.sample_end")
    if end <= start:
        raise ValueError("universe.sample_end must be after sample_start")
    raw = sec.get("listings")
    if not isinstance(raw, dict) or not raw:
        raise ValueError("universe.listings must be a non-empty object")
    listings = {}
    for asset, w in raw.items():
        field = f"universe.listings[{asset!r}]"
        if not isinstance(w, dict):
            raise ValueError(f"{field} must be an object")
        listed = parse_ts(w.get("listed"), f"{field}.listed")
        delisted = None if w.get("delisted") is None else parse_ts(w["delisted"], f"{field}.delisted")
        if delisted is not None and delisted <= listed:
            raise ValueError(f"{field}: delisted must be after listed")
        listings[asset] = (listed, delisted)

    in_sample = {a for a, (lo, hi) in listings.items() if lo < end and (hi is None or hi > start)}
    delisted_in_sample = sorted(a for a in in_sample
                                if listings[a][1] is not None and listings[a][1] <= end)
    alive_at_end = {a for a in in_sample
                    if listings[a][0] <= end and (listings[a][1] is None or listings[a][1] > end)}

    trades = sec.get("trades")
    if not isinstance(trades, list) or not trades:
        raise ValueError("universe.trades must be a non-empty list")
    outside, unknown, traded, seen = [], [], set(), set()
    pnl_total, pnl_alive = 0.0, 0.0
    for i, t in enumerate(trades):
        field = f"universe.trades[{i}]"
        tid = t.get("id")
        if tid is None or tid in seen:
            raise ValueError(f"{field}: id is required and must be unique")
        seen.add(tid)
        asset = t.get("asset")
        t0 = parse_ts(t.get("entry_time"), f"{field}.entry_time")
        t1 = parse_ts(t.get("exit_time"), f"{field}.exit_time")
        if t1 <= t0:
            raise ValueError(f"{field}: exit_time must be after entry_time")
        pnl = _finite(t.get("pnl"), f"{field}.pnl")
        pnl_total += pnl
        if asset not in listings:
            unknown.append({"id": tid, "asset": asset})
            continue
        traded.add(asset)
        if asset in alive_at_end:
            pnl_alive += pnl
        lo, hi = listings[asset]
        problems = []
        if t0 < lo:
            problems.append("entry_before_listing")
        if hi is not None and t1 > hi:
            problems.append("exit_after_delisting")
        if problems:
            outside.append({"id": tid, "asset": asset, "problems": problems})

    traded_delisted = sorted(a for a in delisted_in_sample if a in traded)
    flags = []
    if not delisted_in_sample:
        flags.append("no asset in the universe was delisted during the sample: check that the "
                     "list was built point-in-time, not from today's listings")
    elif not traded_delisted:
        flags.append("the strategy never traded an asset that was later delisted: check that "
                     "delisted assets were eligible in the backtest")
    return {
        "assets_in_sample": len(in_sample),
        "assets_delisted_during_sample": delisted_in_sample,
        "assets_delisted_and_traded": traded_delisted,
        "share_of_assets_alive_at_end": len(alive_at_end) / len(in_sample) if in_sample else None,
        "trades": len(trades),
        "trades_outside_tradeable_window": outside,
        "trades_on_unknown_assets": unknown,
        "pnl_total": pnl_total,
        "pnl_from_assets_alive_at_end": pnl_alive,
        "flags": flags,
    }


class _Grid:
    """Bar slots: a fixed step from an anchor, or an explicit trading calendar."""

    def __init__(self, step=None, anchor=0, times=None):
        self.step, self.anchor = step, anchor
        self.times = times
        self.index = {t: i for i, t in enumerate(times)} if times is not None else None

    def slot(self, t):
        if self.index is not None:
            return self.index.get(t)
        return None if (t - self.anchor) % self.step else (t - self.anchor) // self.step

    def time(self, k):
        return self.times[k] if self.times is not None else self.anchor + k * self.step


def series_check(name, bars, grid, k_mad, stale_min):
    field = f"bars.series[{name!r}]"
    if not isinstance(bars, list) or not bars:
        raise ValueError(f"{field} must be a non-empty list")
    rows, off_grid, ohlc_bad, nonpos, zero_vol = [], [], [], [], []
    counts = {}
    for j, b in enumerate(bars):
        f = f"{field}[{j}]"
        t = parse_ts(b.get("time"), f"{f}.time")
        o, h, l, c = (_finite(b.get(k), f"{f}.{k}") for k in ("open", "high", "low", "close"))
        v = _finite(b.get("volume", 0), f"{f}.volume")
        counts[t] = counts.get(t, 0) + 1
        if grid.slot(t) is None:
            off_grid.append(iso(t))
        if min(o, h, l, c) <= 0:
            nonpos.append(iso(t))
        if h < max(o, c) or l > min(o, c) or h < l:
            ohlc_bad.append(iso(t))
        if v == 0:
            zero_vol.append(iso(t))
        rows.append((t, c))
    dupes = sorted(iso(t) for t, n in counts.items() if n > 1)
    rows.sort()
    uniq = []
    for t, c in rows:
        if not uniq or uniq[-1][0] != t:
            uniq.append((t, c))
    # (slot, time, close) for bars on the grid; consecutive slots are adjacent bars.
    on_grid = [(grid.slot(t), t, c) for t, c in uniq if grid.slot(t) is not None]
    missing = []
    if on_grid:
        first, last = on_grid[0][0], on_grid[-1][0]
        present = {k for k, _, _ in on_grid}
        expected = last - first + 1
        missing = [iso(grid.time(k)) for k in range(first, last + 1) if k not in present]
    else:
        expected = 0
    # Close-to-close log returns between adjacent grid bars only.
    rets = []
    for (k0, _, c0), (k1, t1, c1) in zip(on_grid, on_grid[1:]):
        if k1 - k0 == 1 and c0 > 0 and c1 > 0:
            rets.append((t1, math.log(c1 / c0)))
    outliers = []
    if len(rets) >= 10:
        vals = sorted(r for _, r in rets)
        med = vals[len(vals) // 2] if len(vals) % 2 else (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) / 2
        devs = sorted(abs(r - med) for _, r in rets)
        mad = devs[len(devs) // 2] if len(devs) % 2 else (devs[len(devs) // 2 - 1] + devs[len(devs) // 2]) / 2
        if mad > 0:
            outliers = [{"time": iso(t), "log_return": r, "mad_multiple": abs(r - med) / mad}
                        for t, r in rets if abs(r - med) > k_mad * mad]
    stale, run_start, run_len = [], None, 1
    for (k0, t0, c0), (k1, _, c1) in zip(on_grid, on_grid[1:]):
        if c1 == c0 and k1 - k0 == 1:
            if run_len == 1:
                run_start = t0
            run_len += 1
        else:
            if run_len >= stale_min:
                stale.append({"from": iso(run_start), "bars": run_len})
            run_len = 1
    if run_len >= stale_min:
        stale.append({"from": iso(run_start), "bars": run_len})
    return {
        "bars_present": len(on_grid),
        "bars_expected": expected,
        "first": iso(on_grid[0][1]) if on_grid else None,
        "last": iso(on_grid[-1][1]) if on_grid else None,
        "missing": _capped(missing),
        "duplicates": _capped(dupes),
        "off_grid": _capped(off_grid),
        "ohlc_inconsistent": _capped(ohlc_bad),
        "non_positive_price": _capped(nonpos),
        "zero_volume": _capped(zero_vol),
        "stale_runs": stale,
        "return_outliers": outliers,
    }


def bars_section(sec: dict) -> dict:
    has_step, has_cal = "bar_seconds" in sec, "calendar" in sec
    if has_step == has_cal:
        raise ValueError("bars: give exactly one of 'bar_seconds' (a market that trades "
                         "continuously) or 'calendar' (the venue's list of bar open times, "
                         "for a market that trades in sessions)")
    if has_step:
        step_s = sec["bar_seconds"]
        if isinstance(step_s, bool) or not isinstance(step_s, int) or step_s <= 0:
            raise ValueError("bars.bar_seconds must be a positive integer")
        anchor = parse_ts(sec.get("anchor", "1970-01-01T00:00:00Z"), "bars.anchor")
        grid = _Grid(step=step_s * _SEC, anchor=anchor)
    else:
        if "anchor" in sec:
            raise ValueError("bars.anchor applies only with bar_seconds")
        cal = sec["calendar"]
        if not isinstance(cal, list) or len(cal) < 2:
            raise ValueError("bars.calendar must be a list of at least 2 bar open times")
        times = [parse_ts(x, f"bars.calendar[{j}]") for j, x in enumerate(cal)]
        if any(b <= a for a, b in zip(times, times[1:])):
            raise ValueError("bars.calendar must be strictly increasing")
        grid = _Grid(times=times)
    k_mad = _finite(sec.get("outlier_mad_k", 10), "bars.outlier_mad_k")
    stale_min = sec.get("stale_run", 6)
    if isinstance(stale_min, bool) or not isinstance(stale_min, int) or stale_min < 2:
        raise ValueError("bars.stale_run must be an integer >= 2")
    series = sec.get("series")
    if not isinstance(series, dict) or not series:
        raise ValueError("bars.series must be a non-empty object")
    return {name: series_check(name, bars, grid, k_mad, stale_min)
            for name, bars in sorted(series.items())}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be a JSON object")
        out = {}
        if "universe" in payload:
            out["universe"] = universe_section(payload["universe"])
        if "bars" in payload:
            out["bars"] = bars_section(payload["bars"])
        if not out:
            raise ValueError("provide a 'universe' and/or 'bars' section")
    except (ValueError, TypeError, AttributeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
