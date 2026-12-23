# StockSense (rebuild) — Phases 1–4 + minimalist premium UI

Pure Indian stock **analysis** platform. Not a trading platform, no demat
linking, no buy/sell advice. Core analysis is free and ad-free — no premium
code/paywall anywhere.

## Architecture
```
app.py                    Streamlit UI: Market Home, Stock Analysis (7 tabs),
                          Compare (normalised), Screener, Watchlists, Alerts,
                          Portfolio, Events & IPO, Methodology, Admin Status,
                          local login/register
stocksense/
  nse_universe.py         Security master (NSE CSV -> 187 fallback), aliases,
                          search, word-boundary entity matching w/ confidence
  db.py                   SQLite schema + migrations, summary helpers
  stock_data.py           IST market hours, get_chart_data() 1D-5Y, provider
                          abstraction (demo default, delayed yfinance optional)
  sentiment.py            Transparent lexicon tone scorer + evidence aggregation
                          (confidence, explanation, spike detection)
  news_pipeline.py        Safe ingestion: fetch abstraction -> staging ->
                          dedupe -> atomic publish; last-known-good preserved
  technicals.py           SMA/EMA/RSI/MACD/Bollinger/returns/support-resistance,
                          SMA-crossover backtest with costs + drawdown
  analysis.py             Stock page assembly, scorecards, risk checklist,
                          peers, market home, sentiment-vs-price validation
  features.py             Screener/saved screens/CSV, watchlists, alerts,
                          manual portfolio, events/IPO, PDF snapshot (stdlib)
  security.py             HTML escaping + safe URLs for RSS/user/AI text
  config.py               Feeds/settings/disclaimer (no secrets, no premium code)
  auth.py                 Local accounts (PBKDF2) + user_id isolation
  providers.py            Fundamentals/events/IPO CSV import providers
  market_calendar.py      Holiday calendar structure (CSV-imported)
  methodology.py          Methodology/limitations content (also docs/)
data/
  nse_equity.csv / EQUITY_L.csv
                          Official NSE equity list (2,657 securities, 22 Dec 2026;
                          identical copies, loader prefers nse_equity.csv)
  nifty500/50_constituents.csv  Sector + index enrichment
  fallback_universe.json  187-ticker fallback if CSV removed
  templates/              CSV import templates
scripts/                  fetch_nse_universe.py, seed_demo.py,
                          run_scheduled.py (cron), import_data.py
docs/                     Architecture, report, presentation, viva Q&A,
                          competitor positioning, methodology
tests/                    test_phase1/2/3/4.py — stdlib unittest, offline
BUILD_ORDER.md            Phase status + remaining gaps
```

## What's real vs demo (read this before demoing)
- **Real logic:** matching, ingestion safety, sentiment aggregation/confidence,
  technical indicators, screener/watchlists/alerts/portfolio/scorecards/PDF.
- **Demo prices by default:** chart prices are synthetic and badged
  "Demo prices" in the UI. Switch the sidebar **Price data** control to
  "Delayed (Yahoo Finance)" (or set `STOCKSENSE_PROVIDER=yfinance`) for
  delayed Yahoo prices via yfinance — cached, timeout-guarded, badged
  "Delayed · Yahoo Finance", with automatic fallback to labelled demo
  prices if the provider fails. Delayed/prototype only, not real-time and
  not licensed for public redistribution.
- **News:** empty until you load demo fixtures (labelled) or click
  **Refresh real RSS news** in the sidebar (public Economic Times /
  Moneycontrol / Mint feeds; headline + source + time + link stored as
  evidence, article bodies not republished). Failed/empty fetches never
  wipe published evidence (last-known-good preserved).
- **Fundamentals:** clean "not imported yet" state with coverage metrics
  until a lawful CSV is imported — in the Fundamental Analysis tab
  (template download + upload + source name) or via
  `scripts/import_data.py fundamentals …`. Never fabricated; no free
  lawful bulk fundamentals source is wired in.
- **Events/IPO:** seed rows labelled `is_demo=1`; import real rows via CSV.
- **Universe:** full official NSE equity list loaded (2,657 securities:
  EQ 2,457 / BE 167 / BZ 33), retrieved 2026-12-22 from
  https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv
  (`data/EQUITY_L.csv`, identical copy at `data/nse_equity.csv`).
  Refresh by replacing the CSV (or `python scripts/fetch_nse_universe.py`).
  BSE and SME listings are **not** included. The NSE file has no sector
  column; sector enrichment covers only ~497 index constituents, the rest
  are Unclassified. Check NSE terms/redistribution rights before any
  public or commercial deployment.
- **Accounts:** local register/login with user_id isolation for watchlists,
  alerts, portfolio and saved screens. Public deployment still needs HTTPS,
  rate limiting, managed sessions and licensed data.

## Design

Minimalist premium: dark charcoal, off-white text, one mint accent, thin
borders, generous space. Minimal outside, powerful inside — calm Market
Home hero, clean stock header with one chart and three key stats, full
depth inside the analysis tabs, sector heatmap as muted tiles. Theme is
pinned in `.streamlit/config.toml`; Plotly powers the chart (with an
automatic Streamlit line-chart fallback if Plotly is unavailable).

## Run / test

Windows (PowerShell). Run these **one by one**, waiting for each to finish:
```powershell
cd stocksense-rebuild
python -m pip install -r requirements.txt
python scripts/seed_demo.py
python -m streamlit run app.py
```
Then in the sidebar: switch **Price data** to "Delayed (Yahoo Finance)"
for delayed prices, and click **Refresh real RSS news** for real headlines.
Use `python -m` before `pip`/`streamlit` on Windows so the commands are
found even when the Scripts folder is not on PATH.

Price provider: sidebar **Price data** toggle, or before launching:
```powershell
$env:STOCKSENSE_PROVIDER = "yfinance"   # delayed Yahoo prices (prototype)
python -m streamlit run app.py
```
Admin tools (pipeline status/table counts) are hidden by default: tick
**Show admin tools** in the sidebar or set `STOCKSENSE_ADMIN=1`.

```bash
python -m unittest discover -s tests -v   # 49 tests, offline
python scripts/run_scheduled.py --demo    # cron runner smoke check
```
Original prototype is untouched in `../stocksense-original/`.
