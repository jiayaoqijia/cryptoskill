---
name: vike-options-vol
description: How much implied volatility BTC and ETH options price, and whether puts or calls are dearer - Deribit's at-the-money vol, 25-delta risk reversal and butterfly at 7, 30 and 90 days every hour (from December 2026), and Deribit's DVOL 30-day volatility index as hourly candles since 2021-03-24, and the option chain itself (bid, ask, mark, implied vol, open interest per strike; greeks and sizes on Bybit). Use when the user asks "what is BTC implied volatility" / "is the BTC skew negative" / "are puts more expensive than calls on ETH" / "25 delta risk reversal" / "DVOL today" / "how has ETH implied vol moved this month" / "show the BTC option chain" / "open interest by strike for the Friday expiry".
allowed-tools: Bash(vike-data:*)
---

# vike-options-vol

Deribit's implied volatility of BTC or ETH, two reads, and one venue's option chain, 1 request each. **Skew** is read every hour from Deribit's option chain (mark implied vols) and interpolated to fixed tenors; **DVOL** is Deribit's own index. Who traded which options is `vike-options-flow`.

## Call it

Use the first of these that is available:

1. **MCP:** the `options_vol` tool, `view: "skew"` (default; optional `currency`, `tenor`, `start`, `end`, `limit`), `view: "dvol"` (optional `currency`, `start`, `end`, `limit`) or `view: "chain"` (optional `currency`, `venue`, `at`, `expiry`, `type`, `limit`).
2. **CLI:**
   ```bash
   vike-data md options-skew --json                                  # BTC, the last 7 days, 7/30/90-day rows per hour, newest first
   vike-data md options-skew ETH --tenor 30 --limit 48 --json        # ETH 30-day skew, the last 48 hours
   vike-data md options-dvol --json                                  # BTC DVOL, hourly candles, the last 7 days
   vike-data md options-dvol ETH --start 2026-11-10 --end 2026-11-20 --json
   vike-data md options-chain --json                                 # BTC on Bybit now: near-money, up to 8 days, with greeks
   vike-data md options-chain ETH --venue deribit --expiry 2026-12-25 --type P --json   # every listed ETH put of one expiry, hourly
   ```
3. **curl:** the credential is `VIKE_API_KEY`, else `api_key` or `anon_token` from `~/.vike/config.json` (Windows `%USERPROFILE%\.vike\config.json`); with none, get a free anonymous token as `vike-core` says.
   ```bash
   curl -s "https://data.vike.io/v1/marketdata/options/skew?currency=BTC&tenor=30" -H "X-API-KEY: $TOKEN"
   curl -s "https://data.vike.io/v1/marketdata/options/dvol?currency=ETH" -H "X-API-KEY: $TOKEN"
   ```

| Flag | Default | Values |
|---|---|---|
| `[currency]` | `BTC` | `BTC`, `ETH` |
| `--tenor` (skew) | all three | `7`, `30`, `90` days |
| `--start`, `--end` | the 7 days before the end of the hour in progress | ISO-8601 or unix seconds, UTC; `end` exclusive |
| `--limit` | 500 | 1-5000 hours a page, newest first |

`has_more: true` means older hours exist: page back with `--end` = the oldest `ts` of the page.

## Reading skew

Envelope `{currency, tenor, start, end, notes, items, has_more}`; one item per hour and tenor (`ts` the hour in unix seconds, `tenor_days`):

- **`atm_iv`**: the vol at the forward, in vol points (45.2 = 45.2 % a year).
- `iv_call_25`, `iv_put_25`: the vols at 25 delta (Black-76); `null` where the chain does not reach 25 delta.
- **`rr_25`** = `iv_call_25` - `iv_put_25`: **negative when puts are dearer** (downside protection bid), positive when calls are.
- **`bf_25`** = their mean - `atm_iv`: how much the wings cost over the middle.
- `index_price`; `near_expiry`, `far_expiry`: the two Deribit expiries the tenor is interpolated between (in total variance, never extrapolated).

## Reading DVOL

Envelope `{currency, start, end, notes, items, has_more}`; one item per hour, newest first: `ts`, `open`, `high`, `low`, `close` in vol points. The hour in progress is updated until it ends. DVOL is Deribit's 30-day index, so set it beside the `30`-day `atm_iv`, not the 7-day one.

How to read it:

- Compare a level with the same coin's own recent days, not with a fixed number.
- A 7-day `atm_iv` well above the 30-day one: the market prices a move soon (an event or a nearby expiry).
- `rr_25` moving more negative while price falls: protection getting dearer; say so as a change, not as a call on direction.

## Reading the chain

`md options-chain [currency]` (`BTC` default, `ETH`, `SOL` on Bybit only), `--venue bybit|deribit` (default bybit), `--at` (the newest snapshot at or before it, within the day before; default now), `--expiry YYYY-MM-DD`, `--type C|P`, `--limit`. Envelope `{currency, venue, at, coverage, contracts}`; each contract, by expiry then strike: `ts`, `instrument` (Deribit's name, `null` on Bybit), `expiry`, `strike`, `type`, `dte`, `bid`, `ask`, `mark`, `bid_size`, `ask_size`, `index`, `forward` (Deribit), `iv` (vol points), `delta`, `gamma`, `theta`, `vega`, `oi` (contracts), `vol_24h`. A field the venue does not publish is `null`: Bybit has no `instrument` or `forward`; Deribit has no sizes or greeks and quotes `bid`, `ask`, `mark` **in the coin** (BTC, ETH), not USD. Bybit is recorded every minute from 2026-06-10, strikes within 5 % of spot and at most 8 days to expiry (`coverage`); Deribit every listed option, hourly, from December 2026.

## Limits

- Skew history starts **December 2026** (Deribit publishes no past option chains); DVOL from 2021-03-24.
- **A Free account reads the last 30 days** (from 00:00 UTC 30 days back) of both: an earlier `--start` is a 403 that names the paid plans.
- Skew and DVOL: Deribit only, BTC and ETH only. Per strike (quotes, `iv`, `oi`, Bybit greeks) is the chain; past chains exist only from when each venue was first recorded. A Free account reads the chain's last 30 days too.

## Errors

- `HTTP 403: ... history on the Free plan covers the last 30 days ...`: start at or after the date it names, or the history needs a paid plan; show the message as it is.
- A 400 for another currency or tenor: `BTC` or `ETH`; `7`, `30` or `90`.
- Exit code 3 or HTTP 429: the day's requests are used up; show the server's message and stop.

## Anti-patterns

- Don't read `rr_25` as a forecast: it is the price of protection.
- Don't quote implied vol as a percent move over a day: it is annualised.
- Don't mix tenors in one comparison.

## Pairs well with

- `vike-options-flow` for who bought or sold calls and puts on Deribit
- `vike-futures-basis` for what Deribit's dated futures pay over spot
- `vike-perp-funding`, `vike-perp-liquidations` for the perpetual side of the same coin
