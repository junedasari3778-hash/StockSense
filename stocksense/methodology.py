"""Day 6 Methodology page: simple English first, technical detail lower.

Every formula below is copied from the real code (analysis.scorecards
and sentiment.aggregate_evidence), not invented for this page.
"""

LAST_UPDATED = "29 December 2026"

THIRTY_SECOND_ANSWER = """
Every score on StockSense is made by a fixed formula from numbers you
can see. No AI guess, no hidden rating, and no buy or sell advice.
This page is not investment advice.

If there is no data, we show "no evidence" — never a fake zero.
"""

SCORES_TEXT = """
**1. News momentum (0–100)**
Headline tone, averaged with weights. Newer headlines count more
(the weight halves every 5 days), and better-matched, more relevant
headlines count more. No matched headlines = no score, not zero.
One headline is weak evidence, so confidence is capped at 35%.

**2. Technical trend (0–100)**
Starts at 50. Then: short-term average price vs long-term average
price (SMA 20 vs SMA 50, maximum ±25 points), plus (RSI − 50) × 0.3,
plus (where the price sits in its range − 50) × 0.2. The final score
is kept between 0 and 100. It describes the trend — it is not a
signal to buy or sell.

**3. Risk — higher means calmer (0–100)**
100 − yearly volatility %. A calmer stock scores higher. A stock
that jumps up and down a lot scores lower.

**4. Liquidity (0–100)**
Average daily volume (last 20 bars) ÷ 5,000, capped at 100.
Demo volumes are made-up, so this score is demo too when prices
are demo.
"""

DATA_TEXT = """
- **Stock list:** the official NSE list — 2,657 securities.
  BSE-only and SME stocks are not covered yet. Stocks outside the
  NIFTY indices may show sector "Unclassified" instead of a guessed
  sector.
- **Prices:** demo prices (made-up, clearly labelled) by default.
  Delayed Yahoo Finance prices are optional. Prices are not live
  and must never be used for real money decisions.
- **News:** public RSS headlines, matched to companies by name and
  symbol, and shown as evidence with source and time. Matching can
  still mix up group companies (for example, SBI vs SBI Cards).
- **Fundamentals, events and IPOs:** only from lawful files with
  source and date. Nothing is invented to fill a page.
"""

LIMITS_TEXT = """
- News tone can miss sarcasm, context and non-English news.
- Past pattern is not a prediction. Sentiment checking needs at
  least 10 days of real news history before any result is shown.
- Demo or delayed prices must never be used for real decisions.
- Saved watchlists sit in a shared guest space and are not private
  — see the Legal page for the full warning.
- StockSense is analysis and learning only. It does not connect to
  a demat or bank account, and it gives no price targets.
"""

TECHNICAL_TEXT = """
For report and viva detail:

- Headline matching uses word-boundary matching over company names,
  cleaned names, symbols and hand-tuned aliases. The longest alias
  wins overlaps (SBI Cards > SBI, LIC Housing > LIC). Risky
  common-word aliases only match in acronym form.
- News tone uses a transparent finance-word list with negation and
  intensifier handling; every score lists the words that fired.
  Weight = recency decay × match confidence × relevance.
- Technicals (SMA/EMA, Wilder RSI, MACD, Bollinger Bands, returns,
  range position, support/resistance, volatility) are computed from
  the loaded price candles and are descriptive only.
- Sentiment-vs-price association is reported only after at least
  10 days of ingestion history, with sample sizes, at 1/5/20-day
  horizons. Historical association is not a prediction.
- Real-time NSE/BSE data needs an exchange licence, so the public
  site uses labelled demo data by default and delayed data only as
  an option.
"""

# Kept for older imports/tests; values mirror the page above.
METHODOLOGY = {
    "what_stocksense_is": THIRTY_SECOND_ANSWER.strip(),
    "scores": SCORES_TEXT.strip(),
    "data_sources": DATA_TEXT.strip(),
    "limitations": [line.strip("- ").strip()
                    for line in LIMITS_TEXT.strip().splitlines()
                    if line.strip().startswith("-")],
    "technical_detail": TECHNICAL_TEXT.strip(),
}


def methodology_sections():
    """(heading, body) pairs in page order, like legal_sections()."""
    return [("The 30-second answer", THIRTY_SECOND_ANSWER.strip()),
            ("The 4 scores — real formulas", SCORES_TEXT.strip()),
            ("Where the data comes from", DATA_TEXT.strip()),
            ("What StockSense cannot do", LIMITS_TEXT.strip()),
            ("Technical detail (for report and viva)",
             TECHNICAL_TEXT.strip())]


def methodology_text() -> str:
    lines = ["# StockSense methodology\n",
             f"Last updated: {LAST_UPDATED}\n"]
    for heading, body in methodology_sections():
        lines.append(f"## {heading}")
        lines.append(body)
        lines.append("")
    return "\n".join(lines)
