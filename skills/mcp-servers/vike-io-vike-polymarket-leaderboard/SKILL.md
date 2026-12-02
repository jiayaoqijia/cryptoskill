---
name: vike-polymarket-leaderboard
description: Who is winning on Polymarket - every wallet ranked by realized P&L over all time or on the markets resolved in the last 24h, 7d or 30d, by biggest losses, hit rate, resolved markets, volume or trade count, overall or inside one category (Crypto, Sports, Politics, Pop-Culture, Tech), with filters that drop bots and thin samples. Each row carries lifetime and window P&L, the volume-weighted hit rate with its confidence band, volume, average trade and whale / bot / hot / cold tags. Use when the user asks "top Polymarket traders this week" / "who made the most on Polymarket" / "best sports bettors on Polymarket" / "biggest Polymarket losers" / "most accurate Polymarket wallets".
allowed-tools: Bash(vike-data:*)
---

# vike-polymarket-leaderboard

The board vike.io/polymarket shows, one page per call. Pick wallets here, then open one with `vike-polymarket-trader`.

## Call it

Use the first of these that is available:

1. **MCP:** the `polymarket_leaderboard` tool with the optional `category`, `window`, `sort`, `min_resolved`, `min_volume_usd`, `min_avg_usd`, `limit`, `offset`.
2. **CLI:**
   ```bash
   vike-data polymarket leaderboard --window 7d --limit 20 --json                       # this week: P&L of markets resolved this week
   vike-data polymarket leaderboard --category Sports --sort hit_rate --min-avg-usd 20 --json
   vike-data pm leaderboard --sort realized_pnl_asc --limit 10 --json                    # biggest losers, lifetime
   vike-data pm leaderboard --window 30d --limit 50 --offset 50 --json                   # the second page
   ```
3. **curl:** the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json` (Windows `%USERPROFILE%\.vike\config.json`); with none, get a free anonymous token with `curl -s -X POST https://data.vike.io/v1/anon -H 'Content-Type: application/json' -d '{"source":"skill-curl"}'` and save its `token` there as `"anon_token"` (see `vike-core`).
   ```bash
   curl -s "https://data.vike.io/v1/polymarket/leaderboard?window=7d&limit=20" -H "X-API-KEY: $TOKEN"
   ```

| Flag (API name) | Default | Values |
|---|---|---|
| `--category` | `all` | `all`, `Crypto`, `Sports`, `Politics`, `Pop-Culture`, `Tech` (exact spelling); every figure is recomputed on that category only |
| `--window` | `all` | `24h`, `7d`, `30d`, `all` |
| `--sort` | `realized_pnl_window` for 24h / 7d / 30d, `realized_pnl` for `all` | `realized_pnl`, `realized_pnl_asc`, `realized_pnl_window`, `realized_pnl_window_asc`, `hit_rate`, `resolved`, `volume_24h`, `volume_all`, `trades_24h`, `trades_all`, `last_seen`, `markets` |
| `--min-resolved` (`min_resolved`) | 20 | resolved markets, 0 or more; 0 lists wallets too thin for a hit rate |
| `--min-volume-usd` (`min_volume_usd`) | 0 | lifetime USD, buys plus sells |
| `--min-avg-usd` (`min_avg_usd`) | 0 | average trade in USD; 20 drops every wallet tagged `bot` |
| `--limit` | 20 | at most 50 |
| `--offset` | 0 | 0 to 1000 |

`volume_24h` and `trades_24h` rank inside `--window` whatever it is (the names are historical).

## Output

An array, ranked; `[]` means no wallet passes the filters. Each row: `rank` (continues across pages), `proxy_wallet`, `pseudonym`, `display_name` (often empty), `realized_pnl_usd` (lifetime), `realized_pnl_window_usd`, `resolved_markets`, `hit_rate`, `hit_rate_ci`, `volume_all_usd`, `volume_window_usd`, `trades_all`, `trades_window`, `avg_trade_usd`, `markets`, `first_seen`, `last_seen` (ISO-8601 UTC), `tags`.

## Reading

- **Window P&L counts markets by when they RESOLVED**, not when they were traded: a wallet that bet all week on a market resolving next month shows nothing in `7d`. Volume and trades of the window are by trade time.
- **`hit_rate` is a fraction (0.62 = 62 %), volume-weighted**: the share of the wallet's resolved dollar volume that sat in markets it won, not a count of wins. `null` = no resolved volume. Read it as `hit_rate` +/- `hit_rate_ci` (a 95 % band).
- **The top of `--sort hit_rate` is mostly near-certainty buyers, not forecasters.** Checked 2026-12-02 on Sports: the first two wallets had `hit_rate` 1 with $8.2k and $6.9k of P&L on about $5 million of volume each: buying outcomes at 0.99. Set `realized_pnl_usd` against `volume_all_usd` before calling a rate skill.
- `tags`: `whale` (lifetime volume $100k or more), `bot` (average trade under $20 over 100+ trades), `hot` / `cold` (lifetime P&L of +/-$1,000 on 5+ resolved markets). Category tops are often bots with thousands of resolved markets: read `tags` and `avg_trade_usd`, or pass `--min-avg-usd 20`.
- `first_seen` is the first trade in the recorded tape, which starts on 2026-01-01: it does not show that a wallet is new.
- Rebuilt hourly. A windowed figure can be revised (a resolution time can be corrected later); `all` is not. A page fetched after a rebuild can repeat or skip a wallet.
- Addresses are public on-chain data; the board names no one.

## Errors

- `invalid sort: one of realized_pnl, ... Did you mean 'realized_pnl'?` (exit 1): fix the value; the same for `window` and `category`.
- On REST every error is a 400 with `{"error": "..."}` (not `{"detail": ...}`), and **an unknown parameter is refused, not ignored**: `?min_avg=20` answers `unknown query parameter 'min_avg' (this endpoint accepts: ...) — did you mean 'min_avg_usd' for 'min_avg'?`.
- An offset above 1000 is refused: narrow with `--category` or a `--min-*` filter instead of paging deeper.
- Exit code 3: the anonymous token's daily limit; tell the user to run `vike-data login`, do not retry.

## Anti-patterns

- Don't call a wallet skilled from a `7d` rank alone: one large resolution can carry a week. Check `resolved_markets` and the lifetime figure.
- Don't drop `--min-resolved` to 0 and then quote hit rates.
- Don't add `realized_pnl_window_usd` across categories: each category board is computed on its own markets.

## Pairs well with

- `vike-polymarket-trader` - one wallet's record, open positions and correlated wallets
- `vike-polymarket-smart-money` - which markets the profitable cohort is buying now
- `vike-predictfun-leaderboard`, `vike-hl-top-traders` - the same question on Predict.fun and Hyperliquid
