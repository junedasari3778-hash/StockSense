# StockSense build order (Dec 2026 – Apr 2027)

Principle: **foundation first, features second, credibility always.**
Pure analysis only — no trading, no demat, no buy/sell calls or price targets.
Delayed/demo data is labelled; real-time exchange data needs a licence.

## Phase 1 — Foundation (late Dec 2026) ✅ this rebuild
- [x] Clean package, no premium code/gates, HTML escaping, safe URLs
- [x] `nse_universe.py`: NSE CSV security-master loader + 187 fallback, aliases, search
- [x] Entity matching: word boundaries, longest-alias ambiguity handling, confidence
- [x] `db.py`: `get_summary_or_default()`, `has_any_summary()`, indexes, dedupe
- [x] `stock_data.py`: IST market hours, `get_chart_data()` 1D–5Y, provider abstraction, demo fallback
- [x] Offline unit tests (matching, market hours, DB, timeframes, escaping)
- [x] Official NSE equity CSV in `data/` (2,657 securities, 22 Dec 2026)
- [x] Safe news ingestion: staging → dedupe → atomic publish, keep last-known-good

## When do the 12 realistic free premium-style features land?
| # | Feature (rivals charge for it) | Lands |
|---|---|---|
| 1 | Analysis tabs per stock (News/Technical/Fundamental/Peer/Risk/Backtest) | Shell Dec, filled Jan–Feb |
| 2 | Evidence sentiment (headlines+source+confidence behind the score) | **Jan** |
| 3 | Chart on every stock + indicators (SMA/EMA/RSI/MACD/Bollinger) | **Jan** |
| 4 | Screener + saved screens + custom columns | **Jan–Feb** |
| 5 | Multiple watchlists (generous limits) | **Feb** |
| 6 | In-app alerts (price / sentiment spike / RSI / MA cross) | **Feb** |
| 7 | Peer/sector comparison + sector heatmap/breadth | **Feb** |
| 8 | Transparent scorecards (own formula, inputs shown) | **Feb** |
| 9 | Risk/red-flag checklist | **Feb** |
| 10 | Manual portfolio analysis (no demat) | **Feb** |
| 11 | Events/results calendar + IPO info pages | **Feb** |
| 12 | CSV/PDF exports + ad-free core | Exports Feb; **ad-free from day one** |

## Phase 2 — Stock page + analysis sections ✅ built 22 Dec 2026 (ahead of Jan plan)
- [x] Safe news ingestion (fetch abstraction, staging, dedupe, atomic publish,
      last-known-good on failure, ingestion run log, demo fixtures, RSS fetcher)
- [x] Evidence sentiment: headlines+source/time, score, count, confidence,
      term-level explanation, history, spike detection; "Profitable" wording
      replaced with "Positive/Negative news tone"
- [x] Technical tab: SMA/EMA/RSI/MACD/Bollinger, returns, range position,
      support/resistance, volatility; chart for every loaded-universe stock
- [x] Fundamental tab honest-unavailable; Peer/Risk/Backtest tabs working
      (peers need sector data in NSE CSV)
- [x] Market home: indices, gainers/losers, most-news, sentiment leaders/
      laggards, sector heatmap (sample + provider labelled)

## Phase 3 — 12 free premium-style features ✅ built 22 Dec 2026 (ahead of Feb plan)
- [x] Screener + saved screens + custom columns + CSV export
- [x] Multiple watchlists; in-app price/sentiment/RSI/MA-cross alerts
- [x] Peer/sector comparison, transparent scorecards, risk checklist
- [x] Manual portfolio analysis (no demat); events calendar + IPO pages
      (demo seed rows labelled is_demo=1)
- [x] PDF stock snapshot (stdlib writer); ad-free/no-paywall core
- [x] Auth + user_id isolation (local accounts; HTTPS/rate limits still needed publicly)

## Phase 4 — Credibility + must-build ✅ built 22 Dec 2026 (ahead of Mar plan)
- [x] Official NSE equity CSV (2,657: EQ 2,457 / BE 167 / BZ 33) retrieved
      2026-12-22 from https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv
      as `data/EQUITY_L.csv` (+ identical `data/nse_equity.csv`); refresh by
      replacing the CSV. BSE/SME not included; no sector column in the file
      (sector only via NIFTY 500/50 enrichment, ~497 stocks). Check NSE
      terms/redistribution before public/commercial deployment.
- [x] Fetch/import scripts; fundamentals/events/IPO provider CSV imports + templates
- [x] Methodology page/docs; provenance/delay labels; validation horizons
      1/5/20d refusing claims until ≥10 days history
- [x] Demo seed one-command; admin/pipeline status; cron runner script
- [x] Local accounts (PBKDF2) + user_id isolation + ownership checks
- [x] Compare (normalised), market-home/stock-page polish, PDF/CSV exports
- [x] Architecture/ER diagrams, report draft, presentation, viva Q&A,
      competitor positioning, limitations/future scope (docs/)

## Remaining gaps (honest)
- Licensed market data for any public/commercial launch; BSE/SME coverage
- Lawful fundamentals/events/IPO feeds (CSV import ready; source still needed)
- Sector enrichment beyond index constituents; official holiday CSV import
- ≥10 days real ingestion before validation claims; scheduled deployment
- HTTPS, rate limiting, email verification before public accounts

## January 2027 — make every stock page real
- Full NSE universe live; stock page shell for every symbol
- News Analysis tab: evidence headlines, score explanation, sentiment history, spikes
- Technical Analysis tab: indicators, support/resistance, 52-week position, returns
- Market home: indices, gainers/losers, most-news, sentiment leaders, sector heatmap
- Screener v1 (price/change/volume/RSI/sentiment/news volume/sector)
- Auth + `user_id` isolation before any public deployment

## February 2027 — free premium-style layer
- Watchlists, alerts (in-app first; email with rate limits), saved screens
- Peer/sector, scorecards, risk checklist, manual portfolio, events/IPO, exports
- Basic fundamentals only where a lawful source permits, with as-of dates
- AI summaries with caching/quotas (never unlimited free API burn)

## March 2027 — credibility, report, demo (protect this month)
- Sentiment-vs-price backtest/validation; soften/replace "Profitable" wording
- Methodology page: matching, scoring, limitations, data delay, not-advice
- Tests hardened, demo/offline fallback dataset for viva, admin pipeline status
- Project report, architecture/DB diagrams, presentation, viva Q&A

## April 2027 — freeze & submit
- Feature freeze early April; bug fixes only
- Final demo rehearsal on fallback data + live-delayed data
- README/setup verified from a clean machine

## Explicitly not building
Real-time tick feed, analyst targets/consensus, broker reports, demat/execution,
options analytics, complete cleaned fundamentals for all stocks, WhatsApp alerts,
unlimited AI filing chat. (Licensing/regulation/cost — see rival research.)
