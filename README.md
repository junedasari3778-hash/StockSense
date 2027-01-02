<div align="center">

# StockSense

**Understand Indian stocks before you decide.**

Free, ad-free stock analysis for NSE-listed companies — charts, news
sentiment with evidence, technicals, fundamentals, screener, watchlists
and more. Analysis only: no trading, no demat linking, no buy/sell advice.

[![Live Demo](https://img.shields.io/badge/Live%20Demo-stocksense--juned.streamlit.app-7FD8BE?style=for-the-badge)](https://stocksense-juned.streamlit.app/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.40-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Tests](https://img.shields.io/badge/Tests-133%20passing-7FD8BE?style=flat-square)](#testing)
[![Status](https://img.shields.io/badge/Status-College%20final%20project%20in%20progress-D9B36A?style=flat-square)](#roadmap)

**[Open the live demo →](https://stocksense-juned.streamlit.app/)**

_Last updated: 30 December 2026 — Day 7 of the 42-day build: README screenshots, changelog and Week 1 review._

</div>

---

## Screenshots

Real screenshots from the live site on a phone. Prices shown are
**demo prices** (labelled in the app) — not real market prices.

<p align="center">
  <img src="docs/screenshots/home-phone.svg" alt="StockSense homepage on phone: Understand Indian stocks before you decide, search 2,657 NSE stocks, no sign-up" width="300">
  <img src="docs/screenshots/sample-card-phone.svg" alt="Real computed RELIANCE sample card with Demo prices label, technical and risk scores, sample chart" width="300">
  <img src="docs/screenshots/stock-chart-phone.svg" alt="RELIANCE price chart with SMA 20 and volume, demo data" width="300">
</p>

_Homepage (27 Dec 2026) · RELIANCE sample card, demo prices labelled
(27 Dec 2026) · Stock chart with volume, demo data (25 Dec 2026)._

## What is StockSense?

StockSense is a purely Indian stock-**analysis** website covering
**2,657 NSE securities**. Every stock gets its own page with a chart and
separate analysis sections — news, technicals, fundamentals, peers and
risk flags — so you can understand a company calmly before making your
own decision elsewhere.

The idea is simple: features that rival platforms lock behind premium
plans should be free where that is lawful and realistic, every number
should explain itself, and every score should show its evidence.

> **Not a trading platform.** StockSense does not execute trades, link
> demat accounts, or give buy/sell/hold recommendations or price targets.

## Features

- **Market Home** — index snapshot, top gainers/losers, most-in-the-news,
  news-tone leaders and sector view
- **Stock Analysis** — one page per stock with chart (1D–5Y) and tabs for
  overview, news sentiment, technicals, fundamentals, peers, risk
  checklist and validation
- **News sentiment with evidence** — headlines from public RSS feeds
  (Economic Times, Moneycontrol, Mint) matched to companies with
  word-boundary entity matching; every score links back to the headlines
  behind it, with confidence and explanation
- **Technical analysis** — SMA/EMA, RSI, MACD, Bollinger Bands, returns,
  support/resistance, and an SMA-crossover backtest with costs and
  drawdown
- **Fundamentals** — clean import-based module (CSV template + upload
  with source name); numbers are never fabricated, and an honest
  "not imported yet" state is shown until a lawful source is loaded
- **Compare** — normalised multi-stock comparison
- **Screener** — filters, saved screens, custom columns, CSV export
- **Watchlists, Alerts, Portfolio** — multiple watchlists, price /
  sentiment / technical alerts, manual portfolio analysis
- **Events & IPO** — results/events calendar and IPO information pages
  (seed rows are labelled demo until real data is imported)
- **Methodology** — simple-English page: the 30-second answer, the real
  formula for every score, where data comes from, and honest limits
- **Legal** — Disclaimer, Terms and Privacy in simple English
- **No sign-up** — the public site asks for no name, email or password.
  Accounts exist only locally / in admin mode (PBKDF2-hashed passwords,
  no plaintext). Saved watchlists, alerts, portfolio and screens on the
  public site sit in a shared guest space — **not private**, and may be
  visible to other visitors or reset. Never enter sensitive information
- **Dark and light themes** — quiet premium dark by default, warm
  paper-white light theme, toggle in the sidebar
- **Mobile-friendly** — sidebar-only navigation with auto-close on phones

## Honest data labels

StockSense never pretends demo data is real:

| Data | Status |
|---|---|
| Stock universe | Official NSE equity list — 2,657 securities (EQ 2,457 / BE 167 / BZ 33), retrieved 22 Dec 2026. BSE/SME not included; sector data covers ~497 index constituents, the rest are Unclassified |
| Chart prices | **Demo prices by default**, clearly badged in the UI. An optional delayed Yahoo Finance provider is available for local prototype use — delayed, not real-time, not licensed for public redistribution, with automatic fallback to labelled demo prices |
| News | Empty until demo fixtures are loaded (labelled) or real RSS feeds are refreshed; headline, source, time and link stored as evidence — article bodies are not republished |
| Fundamentals / Events / IPO | Import-only via CSV with source attribution; seed/demo rows are labelled. No fabricated numbers |
| Sentiment validation | Needs at least 10 days of real news ingestion before accuracy claims are made |

## Tech stack

- **Python 3.12**
- **Streamlit** — UI (minimalist premium dark/light themes)
- **Plotly** — charts, with automatic Streamlit line-chart fallback
- **SQLite** — local storage for users, watchlists, alerts, portfolio,
  news evidence and sentiment history
- Standard library for analysis logic — matching, sentiment, technicals
  and tests need no heavy dependencies

## Run locally

```bash
git clone https://github.com/junedasari3778-hash/StockSense.git
cd StockSense
python -m pip install -r requirements.txt
python scripts/seed_demo.py
python -m streamlit run app.py
```

Then open the local URL Streamlit prints. In the sidebar you can refresh
real RSS news. For delayed prototype prices locally, install `yfinance`
and switch **Price data** to "Delayed (Yahoo Finance)" (or set
`STOCKSENSE_PROVIDER=yfinance`).

Admin tools are hidden by default; enable locally with
`STOCKSENSE_ADMIN=1`.

## Project structure

```
app.py                  Streamlit UI: Market Home, Stock Analysis,
                        Compare, Screener, Watchlists, Alerts, Portfolio,
                        Events & IPO, Methodology, Legal
stocksense/
  nse_universe.py       Security master, search, entity matching
  stock_data.py         IST market hours, chart data, price providers
  sentiment.py          Transparent tone scorer + evidence aggregation
  news_pipeline.py      Safe RSS ingestion (dedupe, last-known-good)
  technicals.py         Indicators + backtest
  analysis.py           Scorecards, risk checklist, peers, validation
  features.py           Screener, watchlists, alerts, portfolio, PDF
  auth.py               Local/admin accounts (PBKDF2) + user isolation
  legal.py              Disclaimer / Terms / Privacy (simple English)
  methodology.py        Score formulas, data sources, honest limits
  db.py                 SQLite schema + migrations
  providers.py          Fundamentals/events/IPO CSV import
  security.py           HTML escaping + safe URLs
data/                   NSE equity list, constituents, CSV templates
scripts/                Seed demo, fetch universe, scheduled runner, import
docs/                   Architecture, methodology, report, viva Q&A
  screenshots/          Real phone screenshots from the live site
tests/                  Offline unit tests (stdlib unittest)
```

## Testing

```bash
python -m unittest discover -s tests -v
```

133 offline tests covering matching, advanced search, skeleton loading,
dark/light themes, chart, mobile QA, homepage, Legal, Methodology,
sentiment, technicals, ingestion safety, features and auth.

## Changelog — Week 1 of the 42-day build

StockSense is being built in public, one focused task a day
(24 Dec 2026 – 3 Feb 2027), pushed to GitHub the same day.

- **Day 1 (24 Dec)** — Search aliases: 169 symbols / 375 aliases
  (zomato → Eternal, sbi → SBIN, jio → Jio Financial), typo tolerance.
  Extra: honest "✓ Saved" / "✓ PDF ready" button states.
- **Day 2 (25 Dec)** — Chart fixes: price axis no longer starts at 0,
  stronger volume bars, legend below title, scrollable tabs.
- **Day 3 (26 Dec)** — Mobile QA: sidebar toggle overlap, tables swipe
  sideways, pretty dates, plain-English PDF snapshot.
- **Day 4 (27 Dec)** — Homepage v2: clear hero, trust strip, small
  popular chips, real computed RELIANCE sample with demo prices labelled.
- **Day 5 (28 Dec)** — Legal page (Disclaimer / Terms / Privacy) and
  Log in/Register hidden publicly, so "No sign-up" is true.
- **Day 6 (29 Dec)** — Methodology in simple English with the real
  formula for all 4 scores, data sources and honest limits.
- **Day 7 (30 Dec)** — This README: real screenshots, corrected test
  count and account wording, changelog, Week 1 review.

**Week 1 review, in simple English.** Done well: search, chart, phone
layout, homepage, Legal and Methodology are live and phone-checked,
with 133 tests passing. Still weak: prices are demo-labelled, not real;
fundamentals are not imported yet; news sentiment needs 10+ days of
real news history before any accuracy claim; saved items are a shared
guest space, not private. Week 2 is about data trust.

## Roadmap

- [ ] Lawful fundamentals data source / import pipeline
- [ ] Simple-English learning explanations for every metric
- [ ] Daily real RSS sentiment history + validation report (≥10 days)
- [ ] Screener and workspace improvements
- [ ] Final college report, presentation and viva preparation
- [ ] Licensed market-data provider before any real-time claims

## Disclaimer

StockSense is an educational analysis tool and a college final project
in progress. It is **not** investment advice, not a research analyst
service, and not a trading platform. Demo and delayed data are labelled
as such and must not be used for trading decisions. Always do your own
research and consult a SEBI-registered investment adviser before
investing. Market data and news belong to their respective owners;
check source terms before redistribution.

## Author

Built by **Juned** — IT engineering student, building StockSense as a
college final project.

- GitHub: [@junedasari3778-hash](https://github.com/junedasari3778-hash)
- Live demo: https://stocksense-juned.streamlit.app/

<!-- Day 10 deploy trigger: 2 Jan 2027 -->
