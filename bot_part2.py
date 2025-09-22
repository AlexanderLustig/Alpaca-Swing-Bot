
                "date","symbol","strategy","planned_entry","planned_stop","planned_target","planned_qty",
                "regime","mode","status","fill_entry","fill_time","exit_price","exit_time","exit_reason",
                "pnl_abs","pnl_pct","rr_hit"
            ])
        w.writerow([date, symbol, strategy, entry, stop, target, qty, regime, mode, status,
                    "","","","","","","",""])
    print(f"[trade_ticket] logged {symbol} -> {TRADES_FILE}")

def log_scan(row: dict) -> None:
    exists = os.path.exists(SCAN_FILE)
    with open(SCAN_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if not exists:
            w.writerow(["date","total","ideas","trend","rsi","rr","news"])
        w.writerow([row.get("date"),row.get("total"),row.get("ideas"),
                    row.get("trend"),row.get("rsi"),row.get("rr"),row.get("news")])

# ==== Universe ================================================================
def load_universe(n: int = 500) -> List[str]:
    p = os.path.join(BASE_DIR, "tickers.txt")
    if not os.path.exists(p):
        # Fallback list (short) if tickers.txt missing
        return ["SPY","QQQ","AAPL","MSFT","NVDA","AMZN","META","TSLA"]
    with open(p, "r", encoding="utf-8") as fh:
        tickers = [t.strip().upper() for t in fh if t.strip()]
    return tickers[:n]

# ==== PLAN ====================================================================
def run_plan():
    today = datetime.now().strftime("%Y-%m-%d")
    universe = load_universe(500)
    total = len(universe)

    picks: List[str] = []
    skipped_403: List[str] = []

    # Walk the universe until we gather up to MAX_IDEAS_PER_DAY with actual data
    for s in universe:
        bars = fetch_bars_daily([s], limit=1)
        if s in bars and not bars[s].empty:
            picks.append(s)
        else:
            skipped_403.append(s)
        if len(picks) >= MAX_IDEAS_PER_DAY:
            break

    if not picks:
        print("[plan] no metrics computed (entitlements or data).")
        # Log a minimal scan row so we can see attempts
        stats = {"date": today, "total": total, "ideas": 0, "trend": 0, "rsi": 0, "rr": 0, "news": 0}
        log_scan(stats)
        return

    stats = {"date": today, "total": total, "ideas": len(picks), "trend": 0, "rsi": 0, "rr": 0, "news": 0}
    print("[scan_stats]", stats)
    log_scan(stats)

    blocks = []
    for sym in picks:
        bars = fetch_bars_daily([sym], 1)
        if sym not in bars or bars[sym].empty:
            print(f"[plan] no data for {sym}, skipping")
            continue
        # close is last 'c'
        close = float(bars[sym].iloc[-1]["c"])
        entry = round(close, 2)
        stop = round(entry * 0.98, 2)    # -2%
        target = round(entry * 1.04, 2)  # +4%
        # naive fixed qty for now
        qty = 1.0

        trade_ticket(today, sym, "demo_strat", entry, stop, target, qty)
        rr = (target - entry) / max(entry - stop, 1e-9)
        blocks.append(
            f"📈 {sym} — Entry {entry:.2f} | Stop {stop:.2f} | Target {target:.2f} | Qty {qty:.0f} | R:R ~ {rr:.2f}"
        )

    header = f"=== Morning Trade Plan ==="
    msg = header + ("\n" + "\n".join(blocks) if blocks else "\nNo qualifying setups today.")
    discord_post(msg)

    plan_path = os.path.join(PLANS_DIR, f"plan_{today}.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump({"date": today, "ideas": picks, "skipped_403_sample": skipped_403[:10]}, f, indent=2)
    print(f"[plan] saved -> {plan_path}")

# ==== EOD =====================================================================
def run_eod():
    try:
        with open(TRADES_FILE, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    except FileNotFoundError:
        print("[eod] no trades.csv found")
        return

    if not rows:
        print("[eod] trades.csv empty")
        return

    for row in rows:
        sym = (row.get("symbol") or "").strip().upper()
        if not sym:
            continue
        bars = fetch_bars_daily([sym], limit=1)
        if sym not in bars or bars[sym].empty:
            print(f"[eod] no data for {sym} (403 or missing)")
            continue
        close = float(bars[sym].iloc[-1].get("c", 0.0) or 0.0)
        row["exit_price"] = close
        row["exit_time"] = datetime.now().isoformat(timespec="seconds")
        # simple classification versus planned bracket
        try:
            entry = float(row.get("planned_entry", "") or 0.0)
            stop  = float(row.get("planned_stop", "")  or 0.0)
            target= float(row.get("planned_target","") or 0.0)
            if close >= target > 0:
                row["exit_reason"] = "target"
            elif stop > 0 and close <= stop:
                row["exit_reason"] = "stop"
            else:
                row["exit_reason"] = "eod_close"
        except Exception:
            # leave classification blank on parse error
            pass

    # write back
    with open(TRADES_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    print("[eod] updated trades.csv")

# ==== REVIEW ==================================================================
def run_review():
    try:
        with open(TRADES_FILE, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    except FileNotFoundError:
        print("[review] no trades.csv found")
        return

    if not rows:
        print("[review] no trades logged yet")
        return

    closed = [r for r in rows if (r.get("exit_price") or "").strip() != ""]
    wins = [r for r in closed
            if float(r.get("exit_price", 0) or 0) >= float(r.get("planned_target", 0) or 0)]
    losses = [r for r in closed
              if float(r.get("exit_price", 0) or 0) <= float(r.get("planned_stop", 0) or 0)]
    win_rate = (len(wins)/len(closed)*100) if closed else 0.0

    msg = (
        "=== Bracket Review ===\n"
        f"Closed: {len(closed)} | Wins: {len(wins)} | Losses: {len(losses)} | Win%: {win_rate:.0f}%"
    )
    discord_post(msg)
    print(msg)

# ==== CLI =====================================================================
def main():
    if len(sys.argv) < 2:
        print("Usage: python bot.py [plan|eod|review|probe]")
        sys.exit(1)
    cmd = sys.argv[1].lower().strip()
    if cmd == "plan":
        run_plan()
    elif cmd == "eod":
        run_eod()
    elif cmd == "review":
        run_review()
    elif cmd == "probe":
        check_data_probe2()
    else:
        print("Usage: python bot.py [plan|eod|review|probe]")

if __name__ == "__main__":
    main()

