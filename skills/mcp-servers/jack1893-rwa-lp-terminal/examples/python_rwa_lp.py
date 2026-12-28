#!/usr/bin/env python3
"""
Zero-dependency Python quickstart for the RWA LP Pools REST API & Remote MCP Server.
Docs: https://rwalp.app/docs | OpenAPI: https://rwalp.app/openapi.json
"""
import json
import os
import urllib.parse
import urllib.request

BASE_URL = "https://rwalp.app"
API_KEY = os.environ.get("RWALP_API_KEY", "").strip()  # Optional (Pro tier)


def request_headers():
    headers = {"Accept": "application/json", "User-Agent": "rwalp-python-example/1.0"}
    if API_KEY:
        headers["X-API-Key"] = API_KEY
    return headers


def fetch_rwa_pools(ticker="NVDA", mechanism="wide_v3", min_tvl=20000, sort="fee1k20_7d", limit=5):
    qs = urllib.parse.urlencode(
        {
            "ticker": ticker,
            "mechanism": mechanism,
            "minTvl": min_tvl,
            "sort": sort,
            "limit": limit,
        }
    )
    req = urllib.request.Request(f"{BASE_URL}/api/pools.json?{qs}", headers=request_headers())
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_mcp_tool(tool_name, arguments):
    payload = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        }
    ).encode("utf-8")
    headers = {**request_headers(), "Content-Type": "application/json"}
    req = urllib.request.Request(f"{BASE_URL}/mcp", data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


if __name__ == "__main__":
    print("=== Top Wide V3 NVDA RWA LP Pools (REST /api/pools.json) ===")
    data = fetch_rwa_pools(ticker="NVDA", mechanism="wide_v3", limit=5)
    for p in data.get("pools", []):
        print(
            f"- {p['pair']} [{p['chain']} · {p['venue']} · {p['poolType']}] "
            f"TVL=${p['tvlUsd']:,} | 7d Net $/1k=${p['feePer1k20_7d']} | conc={p['activeConc']}x"
        )

    print("\n=== 28d Idle NVDA vs On-Chain LP (Remote MCP /mcp) ===")
    mcp_res = call_mcp_tool("compare_idle_vs_lp", {"ticker": "NVDA", "capital_usd": 50000, "horizon_days": 28})
    print(mcp_res["result"]["content"][0]["text"])
