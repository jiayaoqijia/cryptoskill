#!/usr/bin/env python3
"""Point-in-time availability and purge/embargo checks for backtest inputs.

Reads one JSON object on stdin and writes one JSON object on stdout.
Standard library only. Timestamps must be unambiguous:

* ISO 8601 with an explicit offset, e.g. "2025-03-01T08:00:00Z" or
  "2025-03-01T08:00:00+00:00". Naive timestamps are rejected.
* Epoch objects with an explicit unit: {"epoch": 1740816000000, "unit": "ms"}
  where unit is one of "s", "ms", "us", "ns". Integers only.

Sections (all optional, at least one required):

"availability": {
    "decision_time": <ts>,
    "tie_policy": "available" | "unavailable" | "flag",   (default "flag")
    "inputs": [
        {"name": "funding_rate",
         "event_time": <ts> | null,          # when the value refers to / closes
         "bar_open": <ts>, "bar_seconds": 3600,  # alternative to event_time
         "published_time": <ts> | null,      # when the source released it
         "ingested_time": <ts> | null}       # when your system stored it
    ]
}

"purge": {
    "test_start": <ts>, "test_end": <ts>, "embargo_seconds": 0,
    "samples": [{"id": "s1", "label_start": <ts>, "label_end": <ts>}]
}
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

_UNIT_NS = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def parse_ts(value, field: str) -> int:
    """Return integer nanoseconds since the Unix epoch, or raise ValueError."""
    if isinstance(value, dict):
        if set(value) != {"epoch", "unit"}:
            raise ValueError(f"{field}: epoch object needs exactly 'epoch' and 'unit'")
        epoch, unit = value["epoch"], value["unit"]
        if isinstance(epoch, bool) or not isinstance(epoch, int):
            raise ValueError(f"{field}: epoch must be an integer")
        if unit not in _UNIT_NS:
            raise ValueError(f"{field}: unit must be one of {sorted(_UNIT_NS)}")
        return epoch * _UNIT_NS[unit]
    if isinstance(value, str):
        text = value.strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError as exc:
            raise ValueError(f"{field}: not ISO 8601: {value!r}") from exc
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise ValueError(f"{field}: timestamp {value!r} has no UTC offset")
        delta = dt - _EPOCH
        return (delta.days * 86_400 + delta.seconds) * 1_000_000_000 + delta.microseconds * 1_000
    raise ValueError(f"{field}: expected ISO string with offset or epoch object, got {value!r}")


def _optional_ts(item: dict, key: str, field: str):
    if key not in item or item[key] is None:
        return None
    return parse_ts(item[key], f"{field}.{key}")


def _seconds(ns: int) -> float:
    return ns / 1_000_000_000


def check_availability(section: dict) -> dict:
    decision = parse_ts(section["decision_time"], "availability.decision_time")
    tie_policy = section.get("tie_policy", "flag")
    if tie_policy not in ("available", "unavailable", "flag"):
        raise ValueError("availability.tie_policy must be available, unavailable or flag")
    inputs = section.get("inputs")
    if not isinstance(inputs, list) or not inputs:
        raise ValueError("availability.inputs must be a non-empty list")

    results, seen = [], set()
    for i, item in enumerate(inputs):
        field = f"availability.inputs[{i}]"
        name = item.get("name")
        if not isinstance(name, str) or not name:
            raise ValueError(f"{field}: name is required")
        if name in seen:
            raise ValueError(f"{field}: duplicate name {name!r}")
        seen.add(name)

        has_bar = "bar_open" in item or "bar_seconds" in item
        if has_bar and item.get("event_time") is not None:
            raise ValueError(f"{field}: give event_time or bar_open/bar_seconds, not both")
        if has_bar:
            bar_seconds = item.get("bar_seconds")
            if isinstance(bar_seconds, bool) or not isinstance(bar_seconds, int) or bar_seconds <= 0:
                raise ValueError(f"{field}: bar_seconds must be a positive integer")
            event = parse_ts(item["bar_open"], f"{field}.bar_open") + bar_seconds * 1_000_000_000
        else:
            event = _optional_ts(item, "event_time", field)
        published = _optional_ts(item, "published_time", field)
        ingested = _optional_ts(item, "ingested_time", field)

        clocks = {"event": event, "published": published, "ingested": ingested}
        missing = [k for k, v in clocks.items() if v is None]
        known = {k: v for k, v in clocks.items() if v is not None}
        for earlier, later in (("event", "published"), ("published", "ingested"), ("event", "ingested")):
            if earlier in known and later in known and known[later] < known[earlier]:
                raise ValueError(f"{field}: {later}_time is before {earlier}_time")

        if not known:
            status, binding = "unknown", None
        else:
            binding_name = max(known, key=lambda k: known[k])
            binding = known[binding_name]
            if binding > decision:
                status = "late"
            elif binding == decision:
                status = {"available": "available", "unavailable": "late", "flag": "tie"}[tie_policy]
            elif missing:
                status = "unverified"
            else:
                status = "available"

        results.append({
            "name": name,
            "status": status,
            "missing_clocks": missing,
            "latest_known_clock": None if binding is None else binding_name,
            "margin_seconds": None if binding is None else _seconds(decision - binding),
        })

    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    return {"decision_time_ns": decision, "inputs": results, "counts": counts,
            "all_available": counts.get("available", 0) == len(results)}


def check_purge(section: dict) -> dict:
    start = parse_ts(section["test_start"], "purge.test_start")
    end = parse_ts(section["test_end"], "purge.test_end")
    if end < start:
        raise ValueError("purge.test_end is before purge.test_start")
    embargo = section.get("embargo_seconds", 0)
    if isinstance(embargo, bool) or not isinstance(embargo, int) or embargo < 0:
        raise ValueError("purge.embargo_seconds must be a non-negative integer")
    embargo_end = end + embargo * 1_000_000_000
    samples = section.get("samples")
    if not isinstance(samples, list) or not samples:
        raise ValueError("purge.samples must be a non-empty list")

    keep, purged, embargoed, in_test, seen = [], [], [], [], set()
    for i, s in enumerate(samples):
        field = f"purge.samples[{i}]"
        sid = s.get("id")
        if sid is None or sid in seen:
            raise ValueError(f"{field}: id is required and must be unique")
        seen.add(sid)
        a = parse_ts(s["label_start"], f"{field}.label_start")
        b = parse_ts(s["label_end"], f"{field}.label_end")
        if b < a:
            raise ValueError(f"{field}: label_end is before label_start")
        if start <= a and b <= end:
            in_test.append(sid)
        elif a <= end and b >= start:
            purged.append(sid)          # label window overlaps the test window
        elif end < a <= embargo_end:
            embargoed.append(sid)       # starts inside the embargo after the test window
        else:
            keep.append(sid)
    return {"test_samples": in_test, "purged": purged, "embargoed": embargoed, "train_keep": keep}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("input must be a JSON object")
        out = {}
        if "availability" in payload:
            out["availability"] = check_availability(payload["availability"])
        if "purge" in payload:
            out["purge"] = check_purge(payload["purge"])
        if not out:
            raise ValueError("provide an 'availability' and/or 'purge' section")
    except (ValueError, KeyError, TypeError) as exc:
        msg = f"missing field {exc}" if isinstance(exc, KeyError) else str(exc)
        print(json.dumps({"error": msg}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
