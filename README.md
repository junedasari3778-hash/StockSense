<div align="center">

# StockSense

**Understand Indian stocks before you decide.**

Free, ad-free stock analysis for NSE-listed companies — charts, news
sentiment with evidence, technicals, fundamentals, screener, watchlists
and more. Analysis only: no trading, no demat linking, no buy/sell advice.

[![Live Demo](https://img.shields.io/badge/Live%20Demo-stocksense--juned.streamlit.app-7FD8BE?style=for-the-badge)](https://stocksense-juned.streamlit.app/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.40-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![Tests](https://img.shields.io/badge/Tests-74%20passing-7FD8BE?style=flat-square)](#testing)
[![Status](https://img.shields.io/badge/Status-College%20final%20project%20in%20progress-D9B36A?style=flat-square)](#roadmap)

**[Open the live demo →](https://stocksense-juned.streamlit.app/)**

_Last updated: 28 December 2026 — Day 5 Legal page (Disclaimer / Terms / Privacy)._

</div>

---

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
- **Methodology** — how scores are computed, data sources and
  limitations, stated plainly
- **Local accounts** — register/login with per-user data isolation
  (PBKDF2-hashed passwords, no plaintext)
- **Mobile-friendly** — sidebar navigation with auto-close on phones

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
- **Streamlit** — UI (minimalist premium dark theme, pinned in
  `.streamlit/config.toml`)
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
                        Events & IPO, Methodology
stocksense/
  nse_universe.py       Security master, search, entity matching
  stock_data.py         IST market hours, chart data, price providers
  sentiment.py          Transparent tone scorer + evidence aggregation
  news_pipeline.py      Safe RSS ingestion (dedupe, last-known-good)
  technicals.py         Indicators + backtest
  analysis.py           Scorecards, risk checklist, peers, validation
  features.py           Screener, watchlists, alerts, portfolio, PDF
  auth.py               Local accounts (PBKDF2) + user isolation
  db.py                 SQLite schema + migrations
  providers.py          Fundamentals/events/IPO CSV import
  security.py           HTML escaping + safe URLs
data/                   NSE equity list, constituents, CSV templates
scripts/                Seed demo, fetch universe, scheduled runner, import
docs/                   Architecture, methodology, report, viva Q&A
tests/                  Offline unit tests (stdlib unittest)
```

## Testing

```bash
python -m unittest discover -s tests -v
```

78 offline tests covering matching, advanced search, skeleton loading, dark/light themes,
sentiment, technicals, ingestion safety, features and auth.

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
