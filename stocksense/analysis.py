"""Stock page assembly, scorecards, risk, peers, market home (Phases 2-3).

Every number carries its source/labelling. Fundamentals are honestly
'unavailable' until a lawful source with as-of dates is wired in — we do not
fabricate ratios. Scorecards show their formula inputs.
"""
from __future__ import annotations

from . import db, news_pipeline, providers, technicals
from .nse_universe import default_universe
from .sentiment import aggregate_evidence, detect_spike
from .stock_data import get_chart_data

INDICES = [("^NSEI", "NIFTY 50"), ("^NSEBANK", "NIFTY Bank"), ("^BSESN", "SENSEX")]


def scorecards(summary: dict, tech: dict) -> dict:
    """Transparent 0-100 scorecards. Inputs shown; no black box, no verdict."""
    news_score = summary.get("sentiment_score", 50.0) if summary.get("has_news") else None
    cards = {}
    cards["news_momentum"] = {
        "score": news_score,
        "inputs": {"sentiment_score": summary.get("sentiment_score"),
                   "articles": summary.get("article_count", 0),
                   "confidence": summary.get("confidence", 0.0)},
        "formula": "Recency/confidence-weighted headline tone (see News tab). "
                   "None = no evidence, not a zero."}
    if tech.get("available"):
        pts, inputs = 50.0, {}
        if tech.get("sma_20") and tech.get("sma_50"):
            diff = (tech["sma_20"] / tech["sma_50"] - 1) * 100
            pts += max(-25, min(25, diff * 5)); inputs["sma20_vs_sma50_pct"] = round(diff, 2)
        if tech.get("rsi_14") is not None:
            pts += (tech["rsi_14"] - 50) * 0.3; inputs["rsi_14"] = tech["rsi_14"]
        if tech.get("range_position_pct") is not None:
            pts += (tech["range_position_pct"] - 50) * 0.2
            inputs["range_position_pct"] = tech["range_position_pct"]
        cards["technical_trend"] = {
            "score": round(max(0, min(100, pts)), 1), "inputs": inputs,
            "formula": "50 + SMA spread (capped ±25) + (RSI-50)×0.3 + "
                       "(range position-50)×0.2. Describes trend, not a signal."}
        vol = tech.get("annualised_volatility_pct")
        cards["risk"] = {
            "score": None if vol is None else round(max(0, min(100, 100 - vol)), 1),
            "inputs": {"annualised_volatility_pct": vol,
                       "avg_volume": tech.get("avg_volume")},
            "formula": "100 − annualised volatility % (higher = calmer)."}
        avg_vol = tech.get("avg_volume") or 0
        cards["liquidity"] = {
            "score": round(min(100, avg_vol / 5000), 1) if avg_vol else None,
            "inputs": {"avg_volume_20": avg_vol},
            "formula": "min(100, avg 20-bar volume / 5000). Demo volumes are synthetic."}
    return cards


def risk_checklist(summary: dict, tech: dict, evidence: list) -> list[dict]:
    checks = []
    def add(name, status, detail):
        checks.append({"check": name, "status": status, "detail": detail})
    if not summary.get("has_news"):
        add("News evidence", "unknown", "No matched headlines — tone unknown, not neutral.")
    elif summary.get("confidence", 0) < 0.45:
        add("News evidence", "caution",
            f"Only {summary['article_count']} headline(s), low confidence.")
    else:
        add("News evidence", "ok", f"{summary['article_count']} headlines, "
                                   f"confidence {summary['confidence']:.0%}.")
    if summary.get("alert"):
        add("News spike", "caution", "Matched-headline volume is spiking vs baseline.")
    if tech.get("available"):
        vol = tech.get("annualised_volatility_pct")
        if vol is not None:
            add("Volatility", "caution" if vol >= 40 else "ok",
                f"Annualised volatility {vol}% on loaded data.")
        rsi = tech.get("rsi_14")
        if rsi is not None and (rsi >= 70 or rsi <= 30):
            add("RSI extreme", "caution", f"RSI {rsi} — momentum stretched either way.")
        pos = tech.get("range_position_pct")
        if pos is not None and pos >= 95:
            add("Near period high", "caution", f"At {pos}% of loaded range.")
        if (tech.get("avg_volume") or 0) < 10000:
            add("Liquidity", "caution", "Low average volume on loaded data.")
    neg = [e for e in evidence if e.get("label") == "Negative"]
    if neg:
        add("Negative headlines", "caution",
            f"{len(neg)} negative headline(s) in evidence — read them in News tab.")
    add("Fundamentals", "unknown",
        "No lawful fundamentals source wired yet — ratios not shown rather than invented.")
    return checks


def fundamental_section(symbol: str, path=None) -> dict:
    imported = providers.get_fundamentals(symbol, path)
    if imported["available"]:
        return imported
    return {"available": False, "symbol": symbol.upper(),
            "reason": "Fundamentals need a lawful data source with as-of dates "
                      "(statements, ratios, shareholding). Not wired yet — "
                      "StockSense shows 'unavailable' instead of fabricating numbers.",
            "planned_fields": ["Market cap", "P/E, P/B, ROE, ROCE", "Revenue/profit "
                               "growth", "Debt/equity", "Dividend yield",
                               "Shareholding pattern", "Quarterly results"]}


def peer_comparison(symbol, universe=None, path=None, provider=None, limit=8) -> dict:
    universe = universe or default_universe()
    sec = universe.get(symbol)
    if sec is None:
        return {"available": False, "reason": f"{symbol} not in loaded universe."}
    if sec.sector:
        peers = [s for s in universe.securities
                 if s.sector == sec.sector and s.symbol != sec.symbol][:limit]
        basis = f"Same sector: {sec.sector}"
    else:
        peers, basis = [], ("Sector data not in loaded universe (fallback has no "
                            "sectors). Add NSE CSV with sector/industry column.")
    rows = []
    for s in [sec] + peers:
        chart = get_chart_data(s.symbol, "3M", provider=provider)
        tech = technicals.analyse(chart["candles"])
        summ = db.get_summary_or_default(s.symbol, path)
        rows.append({"symbol": s.symbol, "company": s.company_name,
                     "last_close": tech.get("last_close"),
                     "return_1m_pct": tech.get("returns_pct", {}).get("1m"),
                     "rsi_14": tech.get("rsi_14"),
                     "sentiment_score": summ["sentiment_score"] if summ["has_news"] else None,
                     "articles": summ["article_count"], "is_self": s.symbol == sec.symbol})
    return {"available": bool(peers), "basis": basis, "rows": rows,
            "note": "Price/RSI from chart provider (demo/delayed, labelled on stock page)."}


def sentiment_vs_price(symbol, path=None, provider=None) -> dict:
    """Validation: did sentiment-history days precede price moves? Honest
    'not enough history' until ingestion has run for a while."""
    history = news_pipeline.get_sentiment_history(symbol, path, days=90)
    if len(history) < 10:
        return {"available": False,
                "reason": f"Only {len(history)} day(s) of sentiment history. "
                          "Needs ≥10 days of ingestion before any association "
                          "can be measured. No claim made until then."}
    chart = get_chart_data(symbol, "6M", provider=provider)
    closes = {c["time"][:10]: c["close"] for c in chart["candles"]}
    days = sorted(closes)
    pairs = []
    for h in history:
        if h["day"] in closes:
            i = days.index(h["day"])
            if i + 5 < len(days):
                fwd = (closes[days[i + 5]] / closes[h["day"]] - 1) * 100
                pairs.append((h["sentiment_score"], fwd))
    if len(pairs) < 8:
        return {"available": False, "reason": "Sentiment days don't overlap chart days enough."}
    horizons = {}
    for horizon in (1, 5, 20):
        hpairs = []
        for h in history:
            if h["day"] in closes:
                i = days.index(h["day"])
                if i + horizon < len(days):
                    hpairs.append((h["sentiment_score"],
                                   (closes[days[i + horizon]] / closes[h["day"]] - 1) * 100))
        pos = [f for sc, f in hpairs if sc >= 58]
        neg = [f for sc, f in hpairs if sc <= 42]
        horizons[f"{horizon}d"] = {
            "samples": len(hpairs), "positive_samples": len(pos),
            "negative_samples": len(neg),
            "avg_fwd_after_positive_pct": round(sum(pos) / len(pos), 2) if pos else None,
            "avg_fwd_after_negative_pct": round(sum(neg) / len(neg), 2) if neg else None}
    return {"available": True, "samples": len(pairs), "horizons": horizons,
            "avg_fwd_5d_after_positive_pct": horizons["5d"]["avg_fwd_after_positive_pct"],
            "avg_fwd_5d_after_negative_pct": horizons["5d"]["avg_fwd_after_negative_pct"],
            "provider": chart["provider"],
            "note": "Historical association on loaded (demo/delayed) data only. "
                    "Not a prediction, not advice."}


def stock_page(symbol, universe=None, path=None, timeframe="3M", provider=None) -> dict:
    """Everything one stock page needs. Every loaded-universe stock gets one."""
    universe = universe or default_universe()
    sec = universe.get(symbol)
    if sec is None:
        return {"available": False, "reason": f"{symbol} not in loaded universe "
                                              f"({universe.source})."}
    chart = get_chart_data(sec.symbol, timeframe, provider=provider)
    tech = technicals.analyse(chart["candles"])
    evidence = news_pipeline.get_evidence(sec.symbol, path)
    summary = db.get_summary_or_default(sec.symbol, path)
    agg = aggregate_evidence(evidence)
    history = news_pipeline.get_sentiment_history(sec.symbol, path)
    spike = detect_spike(history[-1]["article_count"] if history else 0,
                         [h["article_count"] for h in history[:-1]])
    return {
        "available": True,
        "security": {"symbol": sec.symbol, "company_name": sec.company_name,
                     "isin": sec.isin, "series": sec.series, "sector": sec.sector,
                     "exchange": sec.exchange, "indices": list(sec.indices), "universe_source": universe.source},
        "chart": chart, "technical": tech,
        "news": {"summary": summary, "aggregate": agg, "evidence": evidence,
                 "history": history, "spike": spike},
        "fundamental": fundamental_section(sec.symbol, path),
        "peer": peer_comparison(sec.symbol, universe, path, provider),
        "scorecards": scorecards(summary, tech),
        "risk": risk_checklist(summary, tech, evidence),
        "backtest": technicals.backtest_sma_crossover(chart["candles"]),
        "validation": sentiment_vs_price(sec.symbol, path, provider),
    }


def homepage_sample(symbol="RELIANCE", universe=None, path=None,
                    provider=None) -> dict:
    """Day 4 homepage sample card: the SAME computation the stock page
    shows (chart provider -> technicals -> scorecards, published news
    evidence -> aggregate), minus the heavy peer/backtest sections so
    the homepage stays light. Nothing here is a mock number: scores are
    computed from the loaded candles, the headline (if any) is real
    published evidence with source + date, and the price data keeps its
    demo/delayed label. No evidence = "no evidence yet", never invented.
    """
    universe = universe or default_universe()
    sec = universe.get(symbol)
    if sec is None:
        return {"available": False,
                "reason": f"{symbol} not in loaded universe."}
    chart = get_chart_data(sec.symbol, "3M", provider=provider)
    tech = technicals.analyse(chart["candles"])
    evidence = news_pipeline.get_evidence(sec.symbol, path)
    summary = db.get_summary_or_default(sec.symbol, path)
    agg = aggregate_evidence(evidence)
    top = evidence[0] if evidence else None
    return {
        "available": True,
        "security": {"symbol": sec.symbol,
                     "company_name": sec.company_name,
                     "sector": sec.sector, "exchange": sec.exchange},
        "chart": {k: chart.get(k) for k in
                  ("provider", "requested_provider", "data_kind",
                   "delay_label", "is_demo", "fallback_used",
                   "fallback_reason", "as_of", "generated_at",
                   "timeframe")},
        "closes": [c["close"] for c in chart["candles"]],
        "technical": tech,
        "scorecards": scorecards(summary, tech),
        "news": {"aggregate": agg, "article_count": len(evidence),
                 "top_headline": None if top is None else {
                     "headline": top.get("headline"),
                     "source": top.get("source"),
                     "published_at": top.get("pub_date"),
                     "url": top.get("source_link"),
                     "label": top.get("label")}},
        "source": "StockSense analysis (same computation as the "
                  "stock page)",
    }


def market_home(universe=None, path=None, provider=None, sample=60) -> dict:
    universe = universe or default_universe()
    indices = []
    for sym, name in INDICES:
        chart = get_chart_data(sym, "1M", provider=provider)
        tech = technicals.analyse(chart["candles"])
        indices.append({"symbol": sym, "name": name, "last": tech.get("last_close"),
                        "change_pct": tech.get("change_pct"),
                        "provider": chart["provider"], "delay_label": chart["delay_label"]})
    movers = []
    for sec in universe.securities[:sample]:
        chart = get_chart_data(sec.symbol, "1M", provider=provider)
        tech = technicals.analyse(chart["candles"])
        if tech.get("change_pct") is not None:
            movers.append({"symbol": sec.symbol, "company": sec.company_name,
                           "sector": sec.sector or "Unclassified",
                           "last_close": tech["last_close"],
                           "change_pct": tech["change_pct"]})
    movers.sort(key=lambda r: r["change_pct"], reverse=True)
    summaries = [s for s in db.get_all_summaries(path)
                 if s["positive_count"] + s["negative_count"] + s["neutral_count"] > 0]
    by_news = sorted(summaries, key=lambda s: -(s["positive_count"] +
                      s["negative_count"] + s["neutral_count"]))[:10]
    leaders = sorted(summaries, key=lambda s: -s["sentiment_score"])[:10]
    laggards = sorted(summaries, key=lambda s: s["sentiment_score"])[:10]
    sectors: dict[str, list] = {}
    for m in movers:
        sectors.setdefault(m["sector"], []).append(m["change_pct"])
    heatmap = [{"sector": k, "stocks": len(v),
                "avg_change_pct": round(sum(v) / len(v), 2),
                "advancers": sum(1 for x in v if x > 0),
                "decliners": sum(1 for x in v if x < 0)}
               for k, v in sorted(sectors.items())]
    return {"indices": indices, "gainers": movers[:10], "losers": movers[-10:][::-1],
            "most_news": by_news, "sentiment_leaders": leaders,
            "sentiment_laggards": laggards, "sector_heatmap": heatmap,
            "universe_source": universe.source, "universe_size": len(universe),
            "movers_sample": min(sample, len(universe)),
            "note": "Movers/heatmap computed on a sample of the loaded universe from "
                    "the chart provider (demo/delayed — labelled). Sentiment lists "
                    "come from published news evidence only."}


def compare_normalised(symbols, universe=None, path=None, timeframe="6M",
                       provider=None) -> dict:
    """Compare stocks on normalised performance (rebased to 100), not raw
    prices — raw-price comparison misleads when share prices differ."""
    universe = universe or default_universe()
    series, rows = {}, []
    for symbol in symbols:
        sec = universe.get(symbol)
        if sec is None:
            rows.append({"symbol": symbol.upper(), "available": False,
                         "reason": "Not in loaded universe."})
            continue
        chart = get_chart_data(sec.symbol, timeframe, provider=provider)
        closes = [c["close"] for c in chart["candles"]]
        base = closes[0] if closes else None
        rebased = [round(c / base * 100, 2) for c in closes] if base else []
        series[sec.symbol] = rebased
        tech = technicals.analyse(chart["candles"])
        summ = db.get_summary_or_default(sec.symbol, path)
        rows.append({"symbol": sec.symbol, "company": sec.company_name,
                     "sector": sec.sector or "Unclassified",
                     "available": True, "rebased_end": rebased[-1] if rebased else None,
                     "return_pct": round(rebased[-1] - 100, 2) if rebased else None,
                     "rsi_14": tech.get("rsi_14"),
                     "sentiment_score": summ["sentiment_score"] if summ["has_news"] else None,
                     "articles": summ["article_count"],
                     "provider": chart["provider"],
                     "delay_label": chart["delay_label"]})
    return {"timeframe": timeframe, "rebased_series": series, "rows": rows,
            "note": "Series rebased to 100 at window start. Demo/delayed data, "
                    "labelled per row. Analysis only — not advice."}


def admin_status(universe=None, path=None) -> dict:
    """Pipeline/admin status for the Admin page and scheduled runner."""
    from . import auth
    from .market_calendar import calendar_status
    universe = universe or default_universe()
    db.init_db(path)
    with db.get_connection(path) as conn:
        counts = {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("news", "stock_summary", "sentiment_history",
                            "ingestion_runs", "alerts", "watchlists",
                            "portfolio", "saved_screens", "events", "ipos",
                            "fundamentals", "users")}
        runs = [dict(r) for r in conn.execute(
            "SELECT * FROM ingestion_runs ORDER BY id DESC LIMIT 10")]
        active_alerts = conn.execute(
            "SELECT COUNT(*) FROM alerts WHERE active=1").fetchone()[0]
        demo_rows = conn.execute(
            "SELECT (SELECT COUNT(*) FROM events WHERE is_demo=1) + "
            "(SELECT COUNT(*) FROM ipos WHERE is_demo=1) + "
            "(SELECT COUNT(*) FROM fundamentals WHERE is_demo=1)").fetchone()[0]
    return {"universe_source": universe.source, "universe_size": len(universe),
            "with_sector": sum(1 for s in universe.securities if s.sector),
            "counts": counts, "active_alerts": active_alerts,
            "demo_rows": demo_rows, "recent_ingestion_runs": runs,
            "last_run": runs[0] if runs else None,
            "calendar": calendar_status(),
            "users": len(auth.list_users(path)),
            "note": "Local admin view. Demo rows are labelled; chart provider "
                    "is demo unless STOCKSENSE_PROVIDER=yfinance (delayed)."}
