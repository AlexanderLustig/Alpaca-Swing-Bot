AlpacaSwingBot is a swing-trading research assistant built in Python.
It scans S&P 500 tickers, generates daily trade ideas, logs them to CSV/JSON, and posts to Discord.
All trades are simulated (paper-only) with $1000 starting capital.

⚠️ Disclaimer: Educational use only. Not financial advice. Run on paper/live demo before considering real capital.

🚀 Features

Data: Alpaca Market Data v2 (IEX free tier)

Universe: S&P 500 tickers (tickers.txt)

Modes:

plan → generate morning trade ideas

eod → mark trades with end-of-day exits

review → summarize closed trades, win/loss %, R:R stats

probe → quick entitlement/connection test

Logging:

data/logs/trades.csv (all trades, planned + closed)

data/logs/scan_stats.csv (universe scan stats)

data/plans/plan_YYYY-MM-DD.json (daily plan dump)

Discord integration: automatic webhook posting (or console print if unset)

Portable: runs locally via Python 3.11+, no cloud required

📂 Project Structure
AlpacaSwingBot/
├── bot.py                # main entrypoint
├── healthcheck.ps1       # PowerShell test runner
├── tickers.txt           # universe (S&P 500 list)
├── .env.template         # sample env vars
├── data/
│   ├── logs/
│   │   ├── trades.csv
│   │   └── scan_stats.csv
│   └── plans/
│       └── plan_YYYY-MM-DD.json

⚙️ Setup

Clone repo & enter folder:

git clone https://github.com/<yourname>/AlpacaSwingBot.git
cd AlpacaSwingBot


Create virtual environment:

python -m venv .venv
.\.venv\Scripts\Activate.ps1


Install dependencies:

pip install -r requirements.txt


(If no requirements.txt, install manually: pip install requests pandas python-dotenv)

Configure environment:

Copy .env.template → .env

Fill in:

ALPACA_KEY=your_key
ALPACA_SECRET=your_secret
DISCORD_WEBHOOK_URL=your_webhook_or_blank
PORTFOLIO_START=1000

🖥️ Usage
Manual Runs
.\.venv\Scripts\python.exe .\bot.py probe    # entitlement test
.\.venv\Scripts\python.exe .\bot.py plan     # morning trade plan
.\.venv\Scripts\python.exe .\bot.py eod      # end-of-day update
.\.venv\Scripts\python.exe .\bot.py review   # summary stats

Health Check
.\healthcheck.ps1


Runs probe, plan, eod, review in sequence with sanity checks.

📊 Example Output

Morning Trade Plan

=== Morning Trade Plan (2025-08-21) ===
📈 AA   — Entry 29.15 | Stop 28.57 | Target 30.32 | Qty 3 | R:R ~ 2.02
📈 AAL  — Entry 12.58 | Stop 12.33 | Target 13.08 | Qty 7 | R:R ~ 2.00
📈 AAP  — Entry 55.19 | Stop 54.09 | Target 57.40 | Qty 1 | R:R ~ 2.01


Review

=== Bracket Review ===
Closed: 12 | Wins: 3 | Losses: 2 | Win%: 60%

🛣️ Roadmap
✅ Phase 1 (Aug–Sep 2025) – Baseline

Paper trading only

Logs working, probe/plan/eod/review stable

Manual execution

🔜 Phase 1.5 (Sep–Oct 2025) – Enhancements

Ranker to filter “best” trade ideas

Optional inverse ETFs for bear markets

📅 Phase 2 (Nov 2025–Jan 2026) – Advanced Paper/Small Live

Risk-based sizing & max open trades

Trailing stops engine

Equity curve tracking

First cash-account live test (avoid PDT)

📅 Phase 3+ (2026) – Broker Bridge & Cloud

Robinhood order templates

Cloud scheduling (Task Scheduler → AWS)

Premium feeds, options overlays, regime filters

🤝 Contributing

Pull requests welcome.

📜 License

MIT License — free to use, modify, share.
