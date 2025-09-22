# -*- coding: utf-8 -*-
"""
AlpacaSwingBot (plan | eod | review | probe)

- Universe: reads up to 500 symbols from tickers.txt (falls back to a large-cap default)
- Data: Alpaca Market Data v2 (IEX feed). Works on free/basic tier.
- Outputs:
    data/logs/trades.csv          (appends planned tickets; EOD updates exits)
    data/logs/scan_stats.csv      (one-line summary of each plan run)
    data/plans/plan_YYYY-MM-DD.json
- Discord: posts plan/review if DISCORD_WEBHOOK_URL is set; otherwise prints to console
- CLI:
    python bot.py plan
    python bot.py eod
    python bot.py review
    python bot.py probe
"""

from __future__ import annotations
import os
import sys
import json
import csv
import time
from datetime import datetime
from typing import List, Dict

import requests
import pandas as pd
from dotenv import load_dotenv

# ==== Paths / Folders =========================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
LOGS_DIR = os.path.join(DATA_DIR, "logs")
PLANS_DIR = os.path.join(DATA_DIR, "plans")
for d in (DATA_DIR, LOGS_DIR, PLANS_DIR):
    os.makedirs(d, exist_ok=True)

TRADES_FILE = os.path.join(LOGS_DIR, "trades.csv")
SCAN_FILE = os.path.join(LOGS_DIR, "scan_stats.csv")

# ==== Config / Env ============================================================
load_dotenv()

# If you set ALPACA_DATA_URL in .env, it can be either
#   - https://data.alpaca.markets      (no /v2)
#   - https://data.alpaca.markets/v2   (with /v2)
# We normalize so we can safely append `/stocks/...` without doubling /v2.
DATA_BASE = os.getenv("ALPACA_DATA_URL", "https://data.alpaca.markets/v2").rstrip("/")
HEADERS_DATA = {
    "APCA-API-KEY-ID": os.getenv("ALPACA_KEY", ""),
    "APCA-API-SECRET-KEY": os.getenv("ALPACA_SECRET", ""),
}

DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "").strip()

# Tunables (read but not strictly enforced everywhere yet)
PORTFOLIO_START = float(os.getenv("PORTFOLIO_START", "1000"))
MAX_IDEAS_PER_DAY = int(os.getenv("MAX_IDEAS_PER_DAY", "4"))

# ==== Discord helper ==========================================================
def discord_post(msg: str) -> None:
    if not DISCORD_WEBHOOK_URL:
        print(msg)
        return
    try:
        r = requests.post(DISCORD_WEBHOOK_URL, json={"content": msg}, timeout=15)
        if r.status_code // 100 != 2:
            print(f"[discord] {r.status_code} {r.text[:200]}")
    except Exception as e:
        # We don't want Discord failures to break the bot
        print(f"[discord] error: {e}")

# ==== Data helpers ============================================================
def _stocks_url(symbol: str) -> str:
    """
    Build a clean URL for single-symbol bars, regardless of whether DATA_BASE ends with /v2 or not.
    Examples:
        DATA_BASE = https://data.alpaca.markets          -> https://data.alpaca.markets/stocks/AAPL/bars
        DATA_BASE = https://data.alpaca.markets/v2       -> https://data.alpaca.markets/v2/stocks/AAPL/bars
    """
    base = DATA_BASE.rstrip("/")
    return f"{base}/stocks/{symbol}/bars"

def fetch_bars_daily(symbols: List[str], limit: int = 1) -> Dict[str, pd.DataFrame]:
    """
    Fetch daily bars using IEX (free/basic-compatible), one symbol at a time.
    We intentionally call the single-symbol endpoint to avoid entitlement hiccups.
    """
    out: Dict[str, pd.DataFrame] = {}
    for s in symbols:
        url = _stocks_url(s)
        params = {"timeframe": "1Day", "limit": str(limit), "adjustment": "raw", "feed": "iex"}
        try:
            r = requests.get(url, headers=HEADERS_DATA, params=params, timeout=20)
            if r.status_code == 403:
                print(f"[bars] 403 for {s} (entitlement). Ensure Basic/IEX + correct keys.")
                continue
            if r.status_code != 200:
                print(f"[bars] http={r.status_code} for {s}")
                continue
            # Body must be JSON with "bars"
            try:
                j = r.json() or {}
            except Exception as e:
                print(f"[bars] non-json for {s}: {e}")
                continue
            rows = j.get("bars", [])
            if not isinstance(rows, list) or not rows:
                # no bars
                continue
            df = pd.DataFrame(rows)
            if "t" in df:
                df["t"] = pd.to_datetime(df["t"], utc=True, errors="coerce")
                df = df.sort_values("t").reset_index(drop=True)
            out[s] = df
        except Exception as e:
            print(f"[bars] error for {s}: {e}")
    return out

# Robust probe to confirm keys + entitlement (never crashes)
def check_data_probe2(sym: str = "AAPL") -> None:
    """
    Robust entitlement probe: never crashes, prints clear status, shows URL/env.
    """
    base = (DATA_BASE or "https://data.alpaca.markets/v2").rstrip("/")
    url = f"{base}/stocks/{sym}/bars"
    params = {"timeframe": "1Day", "limit": "1", "adjustment": "raw", "feed": "iex"}

    key_ok = bool(HEADERS_DATA.get("APCA-API-KEY-ID"))
    sec_ok = bool(HEADERS_DATA.get("APCA-API-SECRET-KEY"))
    print(f"[probe] DATA_BASE={base}")
    if not key_ok or not sec_ok:
        missing = []
        if not key_ok: missing.append("ALPACA_KEY")
        if not sec_ok: missing.append("ALPACA_SECRET")
        print(f"[probe] missing env: {', '.join(missing)}")

    try:
        r = requests.get(url, headers=HEADERS_DATA, params=params, timeout=15)
        http = getattr(r, "status_code", None)
        try:
            j = r.json()
            bars = j.get("bars", [])
            bars_count = len(bars) if isinstance(bars, list) else 0
            verdict = "ok" if http == 200 and bars_count >= 1 else "not_ok"
            print(f"[probe] {sym} status={verdict} http={http} bars={bars_count}")
        except Exception:
            # Body wasn't JSON
            txt = getattr(r, "text", "")
            preview = (txt or "")
            if isinstance(preview, str):
                preview = preview[:160].replace("\n", " ")
            else:
                preview = "<no text>"
            print(f"[probe] http={http} non-json body_preview={preview}")
    except Exception as e:
        print(f"[probe] request error: {e.__class__.__name__}: {e}")

# ==== Logging helpers =========================================================
def trade_ticket(date: str, symbol: str, strategy: str, entry: float, stop: float, target: float, qty: float,
                 regime: str = "neutral", mode: str = "paper", status: str = "planned") -> None:
    exists = os.path.exists(TRADES_FILE)
    with open(TRADES_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if not exists:
            w.writerow([
