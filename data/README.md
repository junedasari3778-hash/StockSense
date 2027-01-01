# data/
- `EQUITY_L.csv` / `nse_equity.csv` — **official NSE equity list** (identical
  copies; loader prefers `nse_equity.csv`), retrieved 2026-12-22 from
  https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv
  2,657 securities (EQ 2,457 / BE 167 / BZ 33), sha256
  ed614e375681d2d9a1d99140bdea45620773e3ba750e0928e7fb8eed75272583.
  Refresh by replacing the CSV with a newer download from that URL, or run
  `python scripts/fetch_nse_universe.py`. BSE and SME listings are not in
  this file, and it has no sector column (see constituent files below).
  Check NSE terms/redistribution rights before public/commercial use;
  redistribution rights are not assumed.
- `nifty500_constituents.csv` / `nifty50_constituents.csv` — official NSE
  index constituent files fetched 22 Dec 2026; used for sector (Industry)
  and index-membership enrichment. ~497 stocks get a sector this way;
  the rest honestly show Unclassified.
- `fallback_universe.json` — 187 tickers/aliases from the prototype; used
  only if the NSE CSV is removed.
- `templates/` — CSV import templates (fundamentals, events, IPOs,
  market holidays, sector enrichment).
- `market_holidays.csv` — add the official NSE holiday list here
  (date,name); until then market-open checks model weekends only.
- `stocksense.db` — created at runtime; do not commit/share.

## Fundamentals CSV import (Day 8 validator)
- `symbol` must be in the 2,657 NSE list; `as_of_date` real `YYYY-MM-DD`,
  not future; `source` required (row or import source name).
- Units: `market_cap_cr` in ₹ crore; `pe`/`pb`/`debt_equity` plain ratios;
  `*_pct` fields in percent (e.g. 12.5 means 12.5%).
- Empty optional numbers are allowed. Wrong-typed numbers, negative
  market cap/PE/PB/debt-equity, or promoter holding / dividend yield
  outside 0–100 reject that row with row number + reason. Good rows import.

## Top-10 collection (Day 9, 1 Jan 2027)
- `fundamentals_top10.csv` — RELIANCE, TCS, HDFCBANK, ICICIBANK, INFY,
  SBIN, BHARTIARTL, ITC, LT, HINDUNILVR. Only `promoter_holding_pct`
  filled, from exchange shareholding-pattern filings for the quarter
  ended 2026-09-30 (cross-checked against public summaries of those
  filings; re-verify against the NSE filing before commercial use).
  0 means the filing reports no promoter group.
- All other fields are empty on purpose: not yet verified from a lawful
  public source (annual report / exchange filing). No scraping, no
  Yahoo fundamentals shipped as real, no guessed numbers.
- Check anytime: `python scripts/check_fundamentals_top10.py`
  (rows, source/date, filled fields per stock, validator errors).
- App imports this file once into an empty fundamentals table, so
  coverage honestly shows 10 stocks (0.4% of 2,657).
