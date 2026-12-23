"""Methodology / credibility content (Phase 4), shown in-app and in docs."""

METHODOLOGY = {
    "what_stocksense_is": (
        "A pure analysis website for Indian (NSE) stocks. Users analyse here "
        "and trade elsewhere if they choose. No trading, no demat linking, "
        "no buy/sell/hold advice, no price targets."),
    "universe": (
        "Security master from the official NSE equity list CSV "
        "(data/nse_equity.csv, source/date in data/README.md). Sector and "
        "index membership enriched from official NSE NIFTY 500 / NIFTY 50 "
        "constituent files where available; stocks outside those indices "
        "show sector 'Unclassified' rather than a guessed sector."),
    "headline_matching": (
        "Word-boundary entity matching over company names, cleaned names, "
        "symbols and hand-tuned aliases. Longest alias wins overlaps "
        "(SBI Cards > SBI, LIC Housing > LIC, ITC Hotels > ITC). Risky "
        "common-word aliases (SAIL, UPL, HUL) only match in acronym form. "
        "Every match carries confidence and relevance scores."),
    "sentiment": (
        "Transparent finance-lexicon news-tone scorer with negation and "
        "intensifier handling; every score lists the terms that fired. "
        "Aggregation weights recency, match confidence and relevance. "
        "Confidence reflects article count, source diversity and match "
        "quality; one headline is capped at 35%. 'Positive news tone' is "
        "not 'Profitable' and not a prediction."),
    "technicals": (
        "SMA/EMA, Wilder RSI, MACD, Bollinger Bands, returns, range "
        "position, support/resistance and volatility computed from the "
        "loaded OHLCV candles. Descriptive only — no trading signals."),
    "scorecards": (
        "StockSense's own transparent formulas (inputs shown on the stock "
        "page). Not copied from Trendlyne DVM, MarketsMojo or Tickertape."),
    "data_delay": (
        "Chart prices are synthetic demo data by default, labelled "
        "'provider: demo'. Optional yfinance mode is delayed Yahoo data, "
        "college-prototype only, not licensed for public redistribution. "
        "Real-time NSE/BSE data requires an exchange licence. Every chart "
        "shows provider, delay label and generation time."),
    "fundamentals_events_ipos": (
        "Only from lawful CSV imports with as-of dates and sources "
        "(data/templates/). Demo rows are labelled is_demo=1. Nothing is "
        "fabricated to fill a page."),
    "validation": (
        "Sentiment-vs-price association is reported only after >=10 days "
        "of ingestion history, with sample sizes, at 1/5/20-day horizons. "
        "Historical association is not a prediction."),
    "limitations": [
        "Lexicon sentiment misses sarcasm, context and non-English news.",
        "Headline matching can still mis-assign group-company news.",
        "Demo/delayed prices must never be used for real decisions.",
        "Fundamentals coverage depends on imported lawful data.",
        "Local accounts are college-grade; public deployment needs HTTPS, "
        "rate limiting and managed sessions.",
        "BSE-only and SME listings are not yet covered.",
    ],
}


def methodology_text() -> str:
    lines = ["# StockSense methodology\n"]
    for key, value in METHODOLOGY.items():
        lines.append(f"## {key.replace('_', ' ').title()}")
        if isinstance(value, list):
            lines += [f"- {v}" for v in value]
        else:
            lines.append(value)
        lines.append("")
    return "\n".join(lines)
