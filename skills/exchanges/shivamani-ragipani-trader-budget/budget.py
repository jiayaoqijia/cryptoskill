#!/usr/bin/env python3
"""Account budget, drawdown limits and trade journal.

Daily/weekly loss caps are stop-trading rules, not suggestions: hit the cap,
close the screen. The journal is where the actual learning lives.
Educational tool, not financial advice.
"""
import argparse, csv, json, sys
from datetime import date, timedelta
from pathlib import Path

FIELDS = ["date", "coin", "direction", "entry", "exit", "leverage", "reason",
          "risk_usdt", "reward_usdt", "pnl_usdt", "lesson", "confidence"]


def load_journal(path):
    p = Path(path)
    if not p.exists():
        return []
    with p.open(newline="") as f:
        return list(csv.DictReader(f))


def summarise(rows, account, daily_cap_pct=3.0, weekly_cap_pct=6.0):
    today = date.today()
    def pnl_since(days):
        cutoff = today - timedelta(days=days)
        total = 0.0
        for r in rows:
            try:
                if date.fromisoformat(r["date"]) > cutoff:
                    total += float(r["pnl_usdt"] or 0)
            except (ValueError, KeyError):
                continue
        return total
    day_pnl, week_pnl = pnl_since(1), pnl_since(7)
    wins = [r for r in rows if float(r["pnl_usdt"] or 0) > 0]
    total_pnl = sum(float(r["pnl_usdt"] or 0) for r in rows)
    stop = None
    if account and day_pnl <= -account * daily_cap_pct / 100:
        stop = f"DAILY CAP HIT ({day_pnl:.2f} USDT). Stop trading for today. Close the screen."
    elif account and week_pnl <= -account * weekly_cap_pct / 100:
        stop = f"WEEKLY CAP HIT ({week_pnl:.2f} USDT). Stop trading for the week and review the journal."
    return {"trades": len(rows), "wins": len(wins),
            "win_rate_pct": round(len(wins) / len(rows) * 100, 1) if rows else None,
            "total_pnl_usdt": round(total_pnl, 2),
            "pnl_last_24h_usdt": round(day_pnl, 2),
            "pnl_last_7d_usdt": round(week_pnl, 2),
            "daily_loss_cap_usdt": round(account * daily_cap_pct / 100, 2) if account else None,
            "weekly_loss_cap_usdt": round(account * weekly_cap_pct / 100, 2) if account else None,
            "stop_trading": stop,
            "note": "Small samples prove nothing. Judge process (rules followed?) before PnL."}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--journal", default="trader/journal.csv")
    sub = ap.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add", help="append a journal entry")
    for field in FIELDS:
        add.add_argument(f"--{field.replace('_', '-')}", default="" if field not in ("date",) else date.today().isoformat())
    summ = sub.add_parser("summary")
    summ.add_argument("--account", type=float, help="account size USDT for cap checks")
    summ.add_argument("--daily-cap-pct", type=float, default=3.0)
    summ.add_argument("--weekly-cap-pct", type=float, default=6.0)
    summ.add_argument("--json", action="store_true")
    budget = sub.add_parser("budget", help="today's risk budget")
    budget.add_argument("--account", type=float, required=True)
    budget.add_argument("--risk-pct", type=float, default=1.0)
    budget.add_argument("--max-trades", type=int, default=2)
    args = ap.parse_args()

    if args.cmd == "add":
        path = Path(args.journal)
        path.parent.mkdir(parents=True, exist_ok=True)
        new = not path.exists()
        row = {f: getattr(args, f) for f in FIELDS}
        try:
            date.fromisoformat(row["date"])
        except ValueError:
            print(f"Refused: --date must be YYYY-MM-DD, got {row['date']!r}"); return 2
        for num in ("entry", "exit", "leverage", "risk_usdt", "reward_usdt", "pnl_usdt", "confidence"):
            if row[num] not in ("", None):
                try:
                    float(row[num])
                except ValueError:
                    print(f"Refused: --{num.replace('_','-')} must be numeric, got {row[num]!r}"); return 2
        if row["direction"] and row["direction"] not in ("long", "short"):
            print("Refused: --direction must be long or short"); return 2
        with path.open("a", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=FIELDS)
            if new:
                writer.writeheader()
            writer.writerow(row)
        print(f"Journalled: {row['date']} {row['coin']} {row['direction']} pnl {row['pnl_usdt']} USDT -> {path}")
        return 0
    if args.cmd == "budget":
        per_trade = args.account * args.risk_pct / 100
        print(f"Account {args.account:.2f} USDT | risk/trade {args.risk_pct}% = {per_trade:.2f} USDT | "
              f"max {args.max_trades} trades | worst day if all stop out: {per_trade*args.max_trades:.2f} USDT")
        print("Daily cap 3% / weekly 6% / monthly 10% are stop-trading rules. Hit one, close the screen.")
        return 0
    rows = load_journal(args.journal)
    s = summarise(rows, args.account, args.daily_cap_pct, args.weekly_cap_pct)
    if args.json:
        print(json.dumps(s, indent=2)); return 0
    print(f"Trades {s['trades']} | win rate {s['win_rate_pct']}% | total PnL {s['total_pnl_usdt']} USDT")
    print(f"Last 24h {s['pnl_last_24h_usdt']} USDT (cap -{s['daily_loss_cap_usdt']}) | "
          f"last 7d {s['pnl_last_7d_usdt']} USDT (cap -{s['weekly_loss_cap_usdt']})")
    if s["stop_trading"]:
        print(s["stop_trading"])
    print(s["note"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
