#!/usr/bin/env python3
"""Build bars from the trades of one product, and compare how well each bar type behaves.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only. Timestamps: ISO 8601 with an offset, or
{"epoch": <int>, "unit": "s"|"ms"|"us"|"ns"}.

{
  "trades": [{"time": <ts>, "price": 101.5, "size": 3, "side": "buy" | "sell" (optional)}],
  -- or, for large files, read line by line --
  "trades_csv": {"path": "trades.csv", "time_unit": null | "s" | "ms" | "us" | "ns",
                 "columns": {"time": "time", "price": "price", "size": "size", "side": null}},
  "multiplier": 1,                   # value of one unit of price x size (contract size, FX)
  "breaks": [<ts>, ...],             # optional: session ends; no bar spans a break. A bar
                                     # cut by a break is flagged closed_by_break and does
                                     # not update the expected-size estimates
  "include_bars": true,              # false: summaries and diagnostics only
  "variance_subperiod": "month" | "week",   # optional: subsets for the variance-of-variance check
  "bars": [
    {"name": "1h", "type": "time", "seconds": 3600, "anchor": <ts, optional>},
    {"type": "tick" | "volume" | "dollar", "threshold": 1000},
    {"type": "tick_imbalance" | "volume_imbalance" | "dollar_imbalance"
             | "tick_runs" | "volume_runs" | "dollar_runs",
     "initial_expected_ticks": 500, "warmup_ticks": 2000, "ewma_span": 20,
     "expected_ticks": "ewma" | "fixed",         # optional, default "ewma" (the book)
     "expected_ticks_bounds": [50, 5000]}       # optional, guards against runaway thresholds
  ]
}

Trade sign b: the given side if every trade has one, otherwise the tick rule
(b = sign of the price change, or the previous b when the price is unchanged).
Trades before the first price change have b = 0 under the tick rule and are
counted as unsigned.

Standard bars close when the bar's elapsed time interval ends (time), or when its
cumulative ticks, volume or dollar value reach the threshold (a trade is never
split, so a bar can overshoot).

Information-driven bars (Lopez de Prado, 2018, section 2.3.2), with x = 1 (tick),
size (volume) or price x size x multiplier (dollar):
    imbalance:  theta = |sum b x|                 closes when theta >= E[T] * |E[b x]|
    runs:       theta = max(sum_{b=+1} x, sum_{b=-1} x)
                closes when theta >= E[T] * max(P[b=+1] E[x | b=+1], (1 - P[b=+1]) E[x | b=-1])
Runs count all buys and all sells in the bar; they are not uninterrupted
sequences. The book estimates E[T], E[b x], P[b=+1] and E[x | b=+-1] as
exponentially weighted moving averages over prior bars but gives no window,
so here: E[T] starts at initial_expected_ticks and the others start from the
warm-up trades, which are not put into bars. After each bar closes, each is
updated by an EWMA (alpha = 2 / (ewma_span + 1)) of the closed bar's tick
count, mean b x, share of buy trades, and mean x per buy and per sell trade
(skipped when the bar has none). A threshold only ever uses completed bars.
E[T] is clipped to expected_ticks_bounds if given. With expected_ticks "fixed",
E[T] stays at initial_expected_ticks and only the imbalance or run expectations
are updated. Updating E[T] from bars that the rule itself cut short can make
E[T] shrink bar after bar (for runs bars, max(buys, sells) >= T/2 while the
threshold is about E[T]/2); the output reports the path of E[T] and how often
it was clipped, so a collapse is visible.

A bar is labelled with the time of its last trade (when it is first known). The
last, unfinished bar of each type is dropped and reported.

Diagnostics per bar type (close-to-close log returns between consecutive bars):
bars per ISO week (full weeks only) and its coefficient of variation; return
lag-1 autocorrelation, skewness, excess kurtosis and the Jarque-Bera statistic
with its chi-square(2) p-value; and the coefficient of variation of the return
variance across subperiods (calendar months, or ISO weeks with variance_subperiod
"week"; the book compares the variance of monthly variances, but a scale-free
coefficient of variation is needed to compare bar types of different sizes).
"""

from __future__ import annotations

import csv
import json
import math
import sys
from datetime import datetime, timezone

_UNIT_NS = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_SEC = 1_000_000_000
_WEEK = 7 * 86_400 * _SEC
_STANDARD = {"tick", "volume", "dollar"}
_INFO = {f"{m}_{k}" for m in ("tick", "volume", "dollar") for k in ("imbalance", "runs")}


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


def _pos_int(x, field: str, minimum: int = 1) -> int:
    if isinstance(x, bool) or not isinstance(x, int) or x < minimum:
        raise ValueError(f"{field} must be an integer >= {minimum}")
    return x


def _side(value, field: str) -> int:
    if value in ("buy", 1):
        return 1
    if value in ("sell", -1):
        return -1
    raise ValueError(f"{field} must be 'buy', 'sell', 1 or -1")


# ---------------------------------------------------------------- trade input

def json_trades(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("trades must be a non-empty list")
    has_side = "side" in rows[0]
    for j, r in enumerate(rows):
        f = f"trades[{j}]"
        if not isinstance(r, dict):
            raise ValueError(f"{f} must be an object")
        if ("side" in r) != has_side:
            raise ValueError("give 'side' on every trade or on none")
        yield (parse_ts(r.get("time"), f"{f}.time"), _finite(r.get("price"), f"{f}.price"),
               _finite(r.get("size"), f"{f}.size"),
               _side(r["side"], f"{f}.side") if has_side else None)


def csv_trades(spec):
    if not isinstance(spec, dict) or not isinstance(spec.get("path"), str):
        raise ValueError("trades_csv needs a 'path'")
    unit = spec.get("time_unit")
    if unit is not None and unit not in _UNIT_NS:
        raise ValueError(f"trades_csv.time_unit must be null (ISO) or one of {sorted(_UNIT_NS)}")
    cols = {"time": "time", "price": "price", "size": "size", "side": None}
    cols.update(spec.get("columns") or {})
    with open(spec["path"], newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        need = [cols[k] for k in ("time", "price", "size")] + ([cols["side"]] if cols["side"] else [])
        missing = [c for c in need if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"trades_csv: missing columns {missing}")
        for j, r in enumerate(reader, start=2):
            f = f"trades_csv line {j}"
            raw_t = r[cols["time"]].strip()
            if unit is None:
                t = parse_ts(raw_t, f"{f} time")
            else:
                try:
                    t = int(raw_t) * _UNIT_NS[unit]
                except ValueError as exc:
                    raise ValueError(f"{f}: time {raw_t!r} is not an integer epoch") from exc
            try:
                price, size = float(r[cols["price"]]), float(r[cols["size"]])
            except ValueError as exc:
                raise ValueError(f"{f}: price and size must be numbers") from exc
            side = None
            if cols["side"]:
                s = r[cols["side"]].strip().lower()
                side = _side({"1": 1, "-1": -1}.get(s, s), f"{f} side")
            yield t, _finite(price, f"{f} price"), _finite(size, f"{f} size"), side


# ---------------------------------------------------------------- bar builders

class _Bar:
    __slots__ = ("start", "end", "open", "high", "low", "close", "volume", "dollar",
                 "ticks", "buy_volume", "sell_volume", "sum_bx", "sum_buy_x", "sum_sell_x",
                 "n_buy", "n_sell")

    def __init__(self, t, p):
        self.start = self.end = t
        self.open = self.high = self.low = self.close = p
        self.volume = self.dollar = self.buy_volume = self.sell_volume = 0.0
        self.sum_bx = self.sum_buy_x = self.sum_sell_x = 0.0
        self.ticks = self.n_buy = self.n_sell = 0

    def add(self, t, p, v, d, b, x):
        self.end, self.close = t, p
        self.high, self.low = max(self.high, p), min(self.low, p)
        self.volume += v
        self.dollar += d
        self.ticks += 1
        self.sum_bx += b * x
        if b > 0:
            self.buy_volume += v
            self.sum_buy_x += x
            self.n_buy += 1
        elif b < 0:
            self.sell_volume += v
            self.sum_sell_x += x
            self.n_sell += 1

    def record(self, extra=None):
        out = {"start": iso(self.start), "end": iso(self.end), "open": self.open,
               "high": self.high, "low": self.low, "close": self.close,
               "volume": self.volume, "dollar": self.dollar, "ticks": self.ticks,
               "buy_volume": self.buy_volume, "sell_volume": self.sell_volume,
               "vwap": self.dollar / self.volume / _Builder.multiplier if self.volume else None}
        if extra:
            out.update(extra)
        return out


class _Builder:
    multiplier = 1.0

    def __init__(self, spec, j):
        f = f"bars[{j}]"
        if not isinstance(spec, dict):
            raise ValueError(f"{f} must be an object")
        self.type = spec.get("type")
        if self.type not in _STANDARD | _INFO | {"time"}:
            raise ValueError(f"{f}.type must be one of {sorted(_STANDARD | _INFO | {'time'})}")
        self.name = spec.get("name") or self.type
        self.bars, self.ends, self.closes = [], [], []
        self.cur = None
        self.warm_left = 0
        if self.type == "time":
            self.step = _pos_int(spec.get("seconds"), f"{f}.seconds") * _SEC
            self.anchor = parse_ts(spec.get("anchor", "1970-01-01T00:00:00Z"), f"{f}.anchor")
            self.slot = None
        elif self.type in _STANDARD:
            self.threshold = _finite(spec.get("threshold"), f"{f}.threshold")
            if self.threshold <= 0:
                raise ValueError(f"{f}.threshold must be > 0")
        else:
            self.kind = self.type.split("_")[0]
            self.runs = self.type.endswith("_runs")
            self.e_t = _finite(spec.get("initial_expected_ticks"), f"{f}.initial_expected_ticks")
            if self.e_t < 1:
                raise ValueError(f"{f}.initial_expected_ticks must be >= 1")
            self.warm_left = _pos_int(spec.get("warmup_ticks"), f"{f}.warmup_ticks", 10)
            mode = spec.get("expected_ticks", "ewma")
            if mode not in ("ewma", "fixed"):
                raise ValueError(f"{f}.expected_ticks must be 'ewma' (the book) or 'fixed'")
            self.fixed_t = mode == "fixed"
            span = _finite(spec.get("ewma_span", 20), f"{f}.ewma_span")
            if span < 1:
                raise ValueError(f"{f}.ewma_span must be >= 1")
            self.alpha = 2.0 / (span + 1.0)
            bounds = spec.get("expected_ticks_bounds")
            if bounds is None:
                self.lo, self.hi = 1.0, math.inf
            else:
                if not isinstance(bounds, list) or len(bounds) != 2:
                    raise ValueError(f"{f}.expected_ticks_bounds must be [min, max]")
                self.lo, self.hi = (_finite(x, f"{f}.expected_ticks_bounds") for x in bounds)
                if not 1 <= self.lo <= self.hi:
                    raise ValueError(f"{f}.expected_ticks_bounds must satisfy 1 <= min <= max")
            self.e_t = min(max(self.e_t, self.lo), self.hi)
            self.w = [0, 0.0, 0, 0.0, 0, 0.0]    # warm-up: n, sum bx, n buy, sum buy x, n sell, sum sell x
            self.e_bx = self.p_buy = self.x_buy = self.x_sell = None
            self.track = {"expected_ticks": [], "threshold": []}
            self.clipped = 0
        self.spec_out = {k: v for k, v in spec.items() if k != "name"}

    def x_of(self, v, d):
        k = self.type.split("_")[0]
        return 1.0 if k == "tick" else (v if k == "volume" else d)

    def threshold_now(self):
        if self.runs:
            return self.e_t * max(self.p_buy * self.x_buy, (1 - self.p_buy) * self.x_sell)
        return self.e_t * abs(self.e_bx)

    def close_bar(self, forced=False):
        b = self.cur
        extra = {"closed_by_break": True} if forced else {}
        if self.type in _INFO:
            extra["threshold"] = self.threshold_now()
        if self.type in _INFO and not forced:
            n = b.ticks
            a = self.alpha
            new_t = self.e_t if self.fixed_t else (1 - a) * self.e_t + a * n
            clipped = min(max(new_t, self.lo), self.hi)
            self.clipped += clipped != new_t
            self.e_t = clipped
            self.e_bx = (1 - a) * self.e_bx + a * b.sum_bx / n
            self.p_buy = (1 - a) * self.p_buy + a * b.n_buy / n
            if b.n_buy:
                self.x_buy = (1 - a) * self.x_buy + a * b.sum_buy_x / b.n_buy
            if b.n_sell:
                self.x_sell = (1 - a) * self.x_sell + a * b.sum_sell_x / b.n_sell
            self.track["expected_ticks"].append(self.e_t)
            self.track["threshold"].append(self.threshold_now())
        self.bars.append(b.record(extra or None))
        self.ends.append(b.end)
        self.closes.append(b.close)
        self.cur = None

    def force_close(self, at):
        """Session break at time `at`: the open bar may not span it. A time bar whose
        interval ends exactly at the break is complete, not cut short."""
        if self.cur is None:
            return
        complete = self.type == "time" and self.anchor + (self.slot + 1) * self.step == at
        self.close_bar(forced=not complete)

    def add(self, t, p, v, d, b):
        x = self.x_of(v, d)
        if self.warm_left:
            w = self.w
            w[0] += 1
            w[1] += b * x
            if b > 0:
                w[2] += 1
                w[3] += x
            elif b < 0:
                w[4] += 1
                w[5] += x
            self.warm_left -= 1
            if not self.warm_left:
                if self.runs and (w[2] == 0 or w[4] == 0):
                    raise ValueError(f"{self.name}: the warm-up has no buy or no sell trades; "
                                     "lengthen warmup_ticks")
                n = w[0]
                self.e_bx = w[1] / n
                self.p_buy = w[2] / n
                self.x_buy = w[3] / w[2] if w[2] else 0.0
                self.x_sell = w[5] / w[4] if w[4] else 0.0
            return
        if self.type == "time":
            slot = (t - self.anchor) // self.step
            if self.cur is not None and slot != self.slot:
                self.close_bar()
            self.slot = slot
        if self.cur is None:
            self.cur = _Bar(t, p)
        cur = self.cur
        cur.add(t, p, v, d, b, x)
        if self.type in _STANDARD:
            level = {"tick": cur.ticks, "volume": cur.volume, "dollar": cur.dollar}[self.type]
            if level >= self.threshold:
                self.close_bar()
        elif self.type in _INFO:
            theta = max(cur.sum_buy_x, cur.sum_sell_x) if self.runs else abs(cur.sum_bx)
            if theta >= self.threshold_now():
                self.close_bar()

    def finish(self):
        dropped = self.cur is not None
        out = {"name": self.name, "spec": self.spec_out, "n_bars": len(self.bars),
               "unfinished_bar_dropped": dropped}
        if self.type in _INFO:
            if self.e_bx is None:
                raise ValueError(f"{self.name}: fewer trades than warmup_ticks")
            et, th = self.track["expected_ticks"], self.track["threshold"]
            out["expected_ticks_path"] = _path(et)
            out["threshold_path"] = _path(th)
            out["expected_ticks_clipped"] = self.clipped
        return out


def _path(xs):
    if not xs:
        return None
    return {"first": xs[0], "min": min(xs), "max": max(xs), "last": xs[-1]}


# ---------------------------------------------------------------- diagnostics

def _moments(r):
    n = len(r)
    m = sum(r) / n
    d = [x - m for x in r]
    m2 = sum(x * x for x in d) / n
    if m2 == 0:
        return m, 0.0, None, None
    skew = sum(x ** 3 for x in d) / n / m2 ** 1.5
    kurt = sum(x ** 4 for x in d) / n / m2 ** 2 - 3.0
    return m, m2, skew, kurt


def diagnostics(ends, closes, subperiod="month"):
    out = {"returns": None, "bars_per_week": None, "subperiod": subperiod, "subperiod_variance_cv": None}
    if len(ends) >= 2:
        span = (ends[-1] - ends[0]) / _SEC
        out["mean_seconds_between_bars"] = span / (len(ends) - 1)
    weeks = {}
    for t in ends:   # ISO weeks start on Monday 00:00 UTC; 1970-01-05 was a Monday
        k = (t - 4 * 86_400 * _SEC) // _WEEK
        weeks[k] = weeks.get(k, 0) + 1
    if weeks:
        first, last = min(weeks), max(weeks)
        full = [weeks.get(k, 0) for k in range(first + 1, last)]   # drop partial first/last week
        if len(full) >= 3:
            m = sum(full) / len(full)
            sd = math.sqrt(sum((c - m) ** 2 for c in full) / (len(full) - 1))
            out["bars_per_week"] = {"weeks": len(full), "mean": m, "sd": sd,
                                    "cv": sd / m if m else None}
    r = [math.log(b / a) for a, b in zip(closes, closes[1:])]
    if len(r) >= 10:
        n = len(r)
        m, m2, skew, kurt = _moments(r)
        ac1 = None
        if m2 > 0:
            ac1 = sum((r[i] - m) * (r[i - 1] - m) for i in range(1, n)) / n / m2
        jb = None if skew is None else n / 6.0 * (skew ** 2 + kurt ** 2 / 4.0)
        out["returns"] = {"n": n, "mean": m, "sd": math.sqrt(m2 * n / (n - 1)),
                          "lag1_autocorrelation": ac1, "skewness": skew,
                          "excess_kurtosis": kurt, "jarque_bera": jb,
                          "jarque_bera_p": None if jb is None else math.exp(-jb / 2.0)}
        months = {}
        for t, x in zip(ends[1:], r):
            dt = datetime.fromtimestamp(t // _SEC, tz=timezone.utc)
            key = (dt.year, dt.month) if subperiod == "month" else ((t // _SEC - 4 * 86_400) // (7 * 86_400),)
            months.setdefault(key, []).append(x)
        variances = []
        for xs in months.values():
            if len(xs) >= 2:
                mm = sum(xs) / len(xs)
                variances.append(sum((x - mm) ** 2 for x in xs) / (len(xs) - 1))
        if len(variances) >= 3:
            mv = sum(variances) / len(variances)
            sv = math.sqrt(sum((v - mv) ** 2 for v in variances) / (len(variances) - 1))
            out["subperiod_variance_cv"] = sv / mv if mv else None
    return out


# ---------------------------------------------------------------- main

def build(payload: dict) -> dict:
    if ("trades" in payload) == ("trades_csv" in payload):
        raise ValueError("give exactly one of 'trades' or 'trades_csv'")
    trades = json_trades(payload["trades"]) if "trades" in payload else csv_trades(payload["trades_csv"])
    mult = _finite(payload.get("multiplier", 1), "multiplier")
    if mult <= 0:
        raise ValueError("multiplier must be > 0")
    _Builder.multiplier = mult
    breaks = sorted(parse_ts(x, f"breaks[{j}]") for j, x in enumerate(payload.get("breaks", [])))
    specs = payload.get("bars")
    if not isinstance(specs, list) or not specs:
        raise ValueError("bars must be a non-empty list of bar specifications")
    builders = [_Builder(s, j) for j, s in enumerate(specs)]
    names = [b.name for b in builders]
    if len(set(names)) != len(names):
        raise ValueError("bar names must be unique (set 'name' when a type repeats)")
    subperiod = payload.get("variance_subperiod", "month")
    if subperiod not in ("month", "week"):
        raise ValueError("variance_subperiod must be 'month' or 'week'")
    include = payload.get("include_bars", True)
    if not isinstance(include, bool):
        raise ValueError("include_bars must be true or false")

    n = unsigned = 0
    prev_t = prev_p = None
    b_prev = 0
    side_mode = None
    bi = 0
    for t, p, v, side in trades:
        if p <= 0 or v <= 0:
            raise ValueError(f"trade {n}: price and size must be > 0")
        if prev_t is not None and t < prev_t:
            raise ValueError(f"trade {n}: trades must be in time order ({iso(t)} after {iso(prev_t)})")
        mode = "given" if side is not None else "tick_rule"
        if side_mode is None:
            side_mode = mode
        elif mode != side_mode:
            raise ValueError("give 'side' on every trade or on none")
        if side is not None:
            b = side
        else:
            b = b_prev if prev_p is None or p == prev_p else (1 if p > prev_p else -1)
            b_prev = b
        unsigned += b == 0
        while bi < len(breaks) and t >= breaks[bi]:
            for bl in builders:
                bl.force_close(breaks[bi])
            bi += 1
        d = p * v * mult
        for bl in builders:
            bl.add(t, p, v, d, b)
        prev_t, prev_p = t, p
        n += 1
    if n == 0:
        raise ValueError("no trades")

    results = []
    for bl in builders:
        res = bl.finish()
        res["diagnostics"] = diagnostics(bl.ends, bl.closes, subperiod)
        if include:
            res["bars"] = bl.bars
        results.append(res)
    return {"settings": {"trades": n, "trade_sign": side_mode, "unsigned_trades": unsigned,
                         "multiplier": mult, "breaks": len(breaks), "variance_subperiod": subperiod},
            "bar_types": results}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be a JSON object")
        out = build(payload)
    except (ValueError, TypeError, AttributeError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
