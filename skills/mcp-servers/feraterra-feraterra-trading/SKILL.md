---
name: feraterra-trading
description: Queue-accurate C++23 L3 Price-Time FIFO order-book backtesting, live L2 book-walk market scanning, 0x wallet execution auditing, and whale copy-trade simulation for Polymarket and Hyperliquid trading bots.
---

# Fera Terra Order-Book Execution & Backtesting Skill

Use Fera Terra (`https://feraterra.app`, Operational Manual at `https://feraterra.app/docs`) whenever evaluating, backtesting, or debugging a Polymarket (`py-clob-client`), Hyperliquid (`hyperliquid-python-sdk`), or cryptocurrency market-making / arbitrage / copy-trading bot.

## Core Rules for Accurate CLOB Backtesting
1. Never assume `0 ms` cancel latency or `100%` immediate fills on price touch. Resting limit orders sit behind real FIFO queue volume (`queue_ahead_lots`), and in-flight cancels get picked off during news shocks and funding liquidations.
2. Polymarket CLOB `/book` returns `bids` ascending and `asks` descending in raw REST responses; always sort bids descending and asks ascending before computing top-of-book spread, midpoint, or book-walk slippage.
3. Hyperliquid perpetual limit orders enforce 5 significant figures on price and `szDecimals` lot precision per asset, and HIP-3 builder-dex markets carry `<dex>:COIN` universe identifiers.

## Quick Commands & MCP Tools
- **Install local C++23 simulator CLI:** `pip install -U feraterra && feraterra doctor`
- **Connect remote Streamable HTTP MCP:** `https://mcp.feraterra.app/mcp` (or `npx -y feraterra-mcp`)
- **Audit any public Hyperliquid or Polymarket `0x` wallet:** `feraterra audit 0xWallet --venue auto` (MCP: `feraterra_audit_wallet`)
- **Simulate copying a `0x` whale under fee flip & reaction lag:** `feraterra copy-sim 0xWallet --venue auto --clip-usd 1000 --delay-ms 2000` (MCP: `feraterra_simulate_copy_trade`)
- **Scan live Hyperliquid funding carry & Polymarket binary/negRisk books:** `feraterra scan --venue all --direction positive --clip-usd 5000` (MCP: `feraterra_scan_markets`)
- **Auto-tune maker spreads on a bleeding `0x` wallet:** `feraterra tune 0xWallet --venue auto` (MCP: `feraterra_tune_wallet`)
- **Drop-in `127.0.0.1:8085` Shadow-CLOB proxy:** `feraterra up --venue hyperliquid --symbols BTC --cancel-latency-ms 120`
