# StockSense architecture

Pure analysis platform — no trading, no demat, no buy/sell advice.

```mermaid
flowchart LR
  NSE[Official NSE CSVs<br/>equity list + index constituents] --> U[nse_universe.py<br/>security master + matching]
  RSS[RSS news feeds] --> NP[news_pipeline.py<br/>staging -> dedupe -> atomic publish]
  U --> NP
  NP --> DB[(SQLite)]
  U --> A[analysis.py<br/>stock page, scorecards, peers, compare, validation]
  DB --> A
  SD[stock_data.py<br/>demo / delayed provider] --> A
  A --> UI[app.py Streamlit]
  F[features.py<br/>screener, watchlists, alerts, portfolio, exports] --> UI
  DB --> F
  AU[auth.py<br/>PBKDF2 local accounts] --> UI
  PR[providers.py<br/>CSV fundamentals/events/IPO imports] --> DB
```

## Database (main tables)
```mermaid
erDiagram
  users ||--o{ watchlists : owns
  users ||--o{ alerts : owns
  users ||--o{ portfolio : owns
  users ||--o{ saved_screens : owns
  watchlists ||--o{ watchlist_items : contains
  news }o--|| stock_summary : aggregates
  sentiment_history }o--|| stock_summary : tracks
  ingestion_runs ||--o{ news_staging : stages
  fundamentals }o--|| stock_summary : "same ticker"
```
Tables: users, watchlists, watchlist_items, alerts, portfolio, saved_screens,
news, news_staging, ingestion_runs, stock_summary, sentiment_history,
events, ipos, fundamentals. user_id=0 is the local guest.

## Key design decisions
- Foundation first: security master + matching accuracy before features.
- Evidence over verdicts: headlines, confidence, formulas shown.
- Honest data: demo/delayed labelled; fundamentals only via lawful imports.
- Stdlib-only core logic; Streamlit is the only required dependency.
- Safe ingestion: failed fetches never wipe published evidence.
