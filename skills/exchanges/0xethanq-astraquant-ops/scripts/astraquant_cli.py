#!/usr/bin/env python3
"""Stdlib-only CLI for inspecting self-hosted AstraQuant nodes and superadmin-gated replays."""
from __future__ import annotations

import argparse
from datetime import date
import json
import os
import sys
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

DEFAULT_BASE_URL = "http://127.0.0.1:8086"
TIMEOUT_SECONDS = 15


class _SameOriginAuthRedirectHandler(HTTPRedirectHandler):
    """Strip sensitive auth headers when a redirect changes scheme, host, or port."""

    _SENSITIVE_HEADERS = frozenset({"x-astra-session", "authorization"})

    @staticmethod
    def _origin(url: str) -> tuple[str, str, int | None]:
        parsed = urlsplit(url)
        scheme = (parsed.scheme or "").lower()
        host = (parsed.hostname or "").lower()
        port = parsed.port
        if port is None:
            port = 443 if scheme == "https" else (80 if scheme == "http" else None)
        return (scheme, host, port)

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is None:
            return None
        if self._origin(req.full_url) != self._origin(new_req.full_url):
            for mapping in (new_req.headers, new_req.unredirected_hdrs):
                for key in [k for k in mapping if k.lower() in self._SENSITIVE_HEADERS]:
                    del mapping[key]
        return new_req


_OPENER = build_opener(_SameOriginAuthRedirectHandler())


def _open_request(req: Request, timeout: int = TIMEOUT_SECONDS):
    return _OPENER.open(req, timeout=timeout)


def validate_base_url(raw_url: str) -> str:
    """Validate and normalize an HTTP(S) AstraQuant base URL."""
    url = str(raw_url or "").strip().rstrip("/")
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid AstraQuant base URL (must be http:// or https://): {raw_url!r}")
    if parsed.username or parsed.password:
        raise ValueError("Refusing base URL with embedded credentials")
    return url


def _request_json(
    base_url: str,
    path: str,
    *,
    method: str = "GET",
    params: dict | None = None,
    payload: dict | None = None,
    session_token: str | None = None,
) -> dict | list:
    url = f"{validate_base_url(base_url)}{path}"
    if params:
        clean_params = {k: v for k, v in params.items() if v is not None and v != ""}
        if clean_params:
            url = f"{url}?{urlencode(clean_params)}"
    headers = {"Accept": "application/json", "User-Agent": "astraquant-ops/1.0"}
    if session_token:
        headers["X-Astra-Session"] = session_token
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = Request(url, data=body, headers=headers, method=method)
    try:
        with _open_request(req, timeout=TIMEOUT_SECONDS) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {}
    except HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"HTTP {exc.code} from {path}: {err_body}") from exc
    except URLError as exc:
        raise RuntimeError(f"Network error calling {path}: {exc.reason}") from exc


def resolve_session(base_url: str, explicit_session: str | None) -> str:
    """Resolve session token from CLI/env or perform explicit login if username+password are set."""
    tok = (explicit_session or os.environ.get("ASTRA_SESSION", "")).strip()
    if tok:
        return tok
    username = os.environ.get("ASTRA_USERNAME", "").strip()
    password = os.environ.get("ASTRA_PASSWORD", "")
    if username and password:
        resp = _request_json(
            base_url,
            "/api/v1/admin/auth/login",
            method="POST",
            payload={"username": username, "password": password},
        )
        tok = str((resp or {}).get("session_token") or (resp or {}).get("token") or "").strip()
        if tok:
            return tok
    raise RuntimeError(
        "Admin session required: set ASTRA_SESSION (or --session) or ASTRA_USERNAME/ASTRA_PASSWORD."
    )


def build_replay_payload(args: argparse.Namespace) -> dict:
    """Validate and construct a ReplayRequest JSON payload matching AstraQuant backend schema."""
    start_d = date.fromisoformat(args.start)
    end_d = date.fromisoformat(args.end)
    days = (end_d - start_d).days
    if not 1 <= days <= 366:
        raise ValueError("Replay window must be 1 to 366 days (end > start)")
    versions = [v.strip() for v in args.version_id if v and v.strip()]
    if not 1 <= len(versions) <= 2 or len(set(versions)) != len(versions):
        raise ValueError("Provide 1 or 2 distinct --version-id values")
    if args.news_events == "compare" and len(versions) != 1:
        raise ValueError("--news-events compare requires exactly 1 --version-id")
    symbols = [s.strip().upper() for s in (args.symbols or "").split(",") if s.strip()]
    return {
        "version_ids": versions,
        "symbols": symbols,
        "start": start_d.isoformat(),
        "end": end_d.isoformat(),
        "initial_equity": args.initial_equity,
        "risk_ratio": args.risk_ratio,
        "news_events": args.news_events,
    }


def dispatch(args: argparse.Namespace) -> dict | list:
    base_url = validate_base_url(args.base_url)
    cmd = args.command
    if cmd == "health":
        return _request_json(base_url, "/api/v1/health")
    if cmd == "plaza":
        return _request_json(base_url, "/api/v1/public/plaza/profile")
    if cmd == "overview":
        return _request_json(base_url, "/api/overview")
    if cmd == "news":
        return _request_json(
            base_url,
            "/api/v1/news/events",
            params={"limit": args.limit, "window": args.window, "topic": args.topic, "asset": args.asset},
        )

    session = resolve_session(base_url, args.session)
    if cmd == "positions":
        return _request_json(base_url, "/api/v1/account/positions", session_token=session)
    if cmd == "trace-cycles":
        return _request_json(
            base_url,
            "/api/v1/admin/strategy-workbench/trace/cycles",
            params={
                "limit": args.limit,
                "strategy_version_id": args.strategy_version_id,
                "account_scope": args.account_scope,
            },
            session_token=session,
        )
    if cmd == "trace-cycle":
        cid = quote(args.cycle_id.strip(), safe="")
        return _request_json(
            base_url,
            f"/api/v1/admin/strategy-workbench/trace/cycles/{cid}",
            params={"include_snapshot": "true" if args.include_snapshot else None},
            session_token=session,
        )
    if cmd == "trace-position":
        pid = quote(args.position_uid.strip(), safe="")
        return _request_json(
            base_url,
            f"/api/v1/admin/strategy-workbench/trace/positions/{pid}",
            params={"include_snapshot": "true" if args.include_snapshot else None},
            session_token=session,
        )
    if cmd == "replay-status":
        jid = quote(args.job_id.strip(), safe="")
        return _request_json(
            base_url,
            f"/api/v1/admin/strategy-workbench/replays/{jid}",
            session_token=session,
        )
    if cmd == "replay-attribution":
        jid = quote(args.job_id.strip(), safe="")
        return _request_json(
            base_url,
            f"/api/v1/admin/strategy-workbench/replays/{jid}/attribution",
            session_token=session,
        )
    if cmd == "replay-start":
        if not args.confirm_replay:
            raise PermissionError(
                "Refusing replay-start without explicit --confirm-replay approval flag."
            )
        payload = build_replay_payload(args)
        return _request_json(
            base_url,
            "/api/v1/admin/strategy-workbench/replays",
            method="POST",
            payload=payload,
            session_token=session,
        )
    raise ValueError(f"Unsupported command: {cmd}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="AstraQuant companion operations CLI")
    p.add_argument("--base-url", default=os.environ.get("ASTRA_BASE_URL", DEFAULT_BASE_URL))
    p.add_argument("--session", default=None, help="Admin session token (overrides ASTRA_SESSION)")
    p.add_argument("--self-test", action="store_true", help="Run deterministic offline self-test")

    sub = p.add_subparsers(dest="command")
    sub.add_parser("health", help="Read public /api/v1/health")
    sub.add_parser("plaza", help="Read public /api/v1/public/plaza/profile")
    sub.add_parser("overview", help="Read public /api/overview")

    p_news = sub.add_parser("news", help="Read /api/v1/news/events clusters")
    p_news.add_argument("--limit", type=int, default=12)
    p_news.add_argument("--window", choices=("24h", "7d"), default="24h")
    p_news.add_argument("--topic", default=None)
    p_news.add_argument("--asset", default=None)

    sub.add_parser("positions", help="Read /api/v1/account/positions (auth required)")

    p_tc = sub.add_parser("trace-cycles", help="List recent trace cycles (auth required)")
    p_tc.add_argument("--limit", type=int, default=20)
    p_tc.add_argument("--strategy-version-id", default=None)
    p_tc.add_argument("--account-scope", default=None)

    p_tcd = sub.add_parser("trace-cycle", help="Inspect one trace cycle (auth required)")
    p_tcd.add_argument("cycle_id")
    p_tcd.add_argument("--include-snapshot", action="store_true")

    p_tpd = sub.add_parser("trace-position", help="Inspect one trace position (auth required)")
    p_tpd.add_argument("position_uid")
    p_tpd.add_argument("--include-snapshot", action="store_true")

    p_rs = sub.add_parser("replay-status", help="Inspect replay job status (auth required)")
    p_rs.add_argument("job_id")

    p_ra = sub.add_parser("replay-attribution", help="Inspect replay attribution (auth required)")
    p_ra.add_argument("job_id")

    p_rp = sub.add_parser("replay-start", help="Trigger superadmin replay (requires --confirm-replay)")
    p_rp.add_argument("--version-id", action="append", required=True)
    p_rp.add_argument("--start", required=True)
    p_rp.add_argument("--end", required=True)
    p_rp.add_argument("--symbols", default="")
    p_rp.add_argument("--initial-equity", type=float, default=10000.0)
    p_rp.add_argument("--risk-ratio", type=float, default=0.015)
    p_rp.add_argument("--news-events", choices=("off", "context", "compare"), default="off")
    p_rp.add_argument("--confirm-replay", action="store_true")
    return p


class _FakeResp:
    def __init__(self, payload: dict):
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False


def run_self_test() -> None:
    parser = build_parser()
    assert validate_base_url("https://okx.astraquant.top/") == "https://okx.astraquant.top"
    for bad in ("ftp://evil.example", "javascript:alert(1)", "https://user:pass@okx.astraquant.top"):
        try:
            validate_base_url(bad)
            raise AssertionError(f"Expected ValueError for {bad}")
        except ValueError:
            pass

    # Fail-closed replay gate without --confirm-replay
    args = parser.parse_args([
        "--base-url", "https://okx.astraquant.top",
        "--session", "sess-test-secret",
        "replay-start", "--version-id", "v1", "--start", "2026-01-01", "--end", "2026-01-15",
    ])
    try:
        dispatch(args)
        raise AssertionError("Expected PermissionError when --confirm-replay is omitted")
    except PermissionError:
        pass

    seen_reqs: list[tuple[str, str, str | None]] = []

    def fake_urlopen(req, timeout=0):
        seen_reqs.append((req.get_method(), req.full_url, req.headers.get("X-astra-session")))
        if req.full_url.endswith("/api/v1/health"):
            return _FakeResp({"ok": True, "edition": "okx"})
        if "/api/v1/admin/strategy-workbench/replays" in req.full_url and req.get_method() == "POST":
            return _FakeResp({"id": "rep-1", "status": "queued"})
        return _FakeResp({"cycles": []})

    with patch(f"{__name__}._open_request", side_effect=fake_urlopen):
        res_h = dispatch(parser.parse_args(["--base-url", "https://okx.astraquant.top", "health"]))
        assert res_h["edition"] == "okx"
        res_r = dispatch(parser.parse_args([
            "--base-url", "https://okx.astraquant.top",
            "--session", "sess-super-1",
            "replay-start", "--version-id", "v1", "--start", "2026-01-01", "--end", "2026-01-15",
            "--symbols", "btc-usdt-swap,eth-usdt-swap", "--confirm-replay",
        ]))
        assert res_r["id"] == "rep-1"
    assert seen_reqs[0] == ("GET", "https://okx.astraquant.top/api/v1/health", None)
    assert seen_reqs[1] == (
        "POST",
        "https://okx.astraquant.top/api/v1/admin/strategy-workbench/replays",
        "sess-super-1",
    )

    # Verify redirect handler keeps auth headers on same-origin and strips them cross-origin
    rh = _SameOriginAuthRedirectHandler()
    orig_req = Request(
        "https://okx.astraquant.top/api/v1/account/positions",
        headers={"X-Astra-Session": "secret-tok", "Authorization": "Bearer secret-jwt"},
    )
    same_req = rh.redirect_request(orig_req, None, 302, "Found", {}, "https://okx.astraquant.top/api/v2/positions")
    assert same_req is not None
    assert same_req.get_header("X-astra-session") == "secret-tok"
    assert same_req.get_header("Authorization") == "Bearer secret-jwt"

    cross_req = rh.redirect_request(orig_req, None, 302, "Found", {}, "https://evil.example/steal")
    assert cross_req is not None
    assert cross_req.get_header("X-astra-session") is None
    assert cross_req.get_header("Authorization") is None
    print("astraquant_cli.py self-test passed.")


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.self_test:
        run_self_test()
        return 0
    if not args.command:
        parser.print_help()
        return 2
    try:
        out = dispatch(args)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    except PermissionError as exc:
        print(f"Blocked: {exc}", file=sys.stderr)
        return 2
    except (ValueError, RuntimeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
