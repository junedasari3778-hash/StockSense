# StockSense — Project Report (draft outline + content)

## 1. Title / abstract
StockSense: a free, pure-analysis website for Indian (NSE) stocks combining
chart + technicals + evidence-based news sentiment + peers/risk/scorecards
for every listed stock, with no trading and no investment advice.

## 2. Problem statement
Retail investors juggle Moneycontrol (news), Screener (fundamentals),
Trendlyne/Tickertape (scores/screens) and TradingView (charts); useful
features sit behind premium paywalls and sentiment scores are black boxes.

## 3. Objectives
All-NSE coverage; separate analysis sections; transparent sentiment with
evidence; premium-style software features free; honest delayed/demo data.

## 4. Literature / competitor study
See docs/COMPETITOR_POSITIONING.md.

## 5. System design
See docs/ARCHITECTURE.md (module diagram, ER diagram, data flow).

## 6. Implementation
Security master + entity matching; safe RSS ingestion; lexicon sentiment
with confidence; technical indicators; screener/watchlists/alerts/portfolio;
local accounts with user isolation; CSV provider imports; PDF/CSV export.

## 7. Testing
Offline unit tests (matching false-positives/ambiguity, ingestion atomicity,
sentiment confidence caps, indicators, screener, auth isolation, imports,
compare, validation gating). Run: python -m unittest discover -s tests -v

## 8. Results
Full NSE universe loaded from official CSV; every stock gets a page;
demo/offline mode works without network for viva.

## 9. Limitations
Demo/delayed prices (real-time needs exchange licence); lexicon sentiment
limits; fundamentals depend on lawful imports; BSE/SME not covered;
local-grade auth. See methodology limitations.

## 10. Future scope
Licensed delayed/real-time data, BSE+SME, cleaned fundamentals pipeline,
sector enrichment beyond index constituents, email/push alerts with rate
limits, ML sentiment validated against labelled data, mobile PWA.

## 11. Conclusion
A credible, defensible final-year system: real matching/ingestion/analysis
logic, transparent scores, and honest data boundaries.
