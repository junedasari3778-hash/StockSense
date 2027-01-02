"""Pure formatting helpers for the Streamlit UI (testable, no Streamlit)."""
from __future__ import annotations

import html as _html

def fmt_num(value, digits=2, suffix=""):
    if value is None:
        return "—"
    try:
        return f"{float(value):,.{digits}f}{suffix}"
    except (TypeError, ValueError):
        return str(value)

def fmt_inr(value):
    return "—" if value is None else "₹" + fmt_num(value)

def fmt_pct(value, signed=True):
    if value is None:
        return "—"
    sign = "+" if signed and float(value) > 0 else ""
    return f"{sign}{float(value):.2f}%"

def fmt_score(value):
    return "No evidence" if value is None else f"{float(value):.0f} / 100"

def data_badge(chart: dict) -> tuple[str, str]:
    """(label, colour) describing price-data honesty for a chart payload."""
    if chart.get("fallback_used"):
        return ("Demo fallback", "orange")
    if chart.get("is_demo") or chart.get("provider") == "demo":
        return ("Demo prices", "orange")
    if chart.get("provider") == "yfinance":
        return ("Delayed · Yahoo Finance", "blue")
    return (str(chart.get("provider") or "Unknown source"), "gray")

def pretty_key(key: str) -> str:
    special = {"rsi_14": "RSI (14)", "sma_20": "SMA 20", "sma_50": "SMA 50",
               "ema_20": "EMA 20", "macd": "MACD", "macd_signal": "MACD signal",
               "macd_histogram": "MACD histogram", "pe": "P/E", "pb": "P/B",
               "roe_pct": "ROE %", "roce_pct": "ROCE %",
               "market_cap_cr": "Market cap (₹ cr)",
               "debt_equity": "Debt / equity",
               "dividend_yield_pct": "Dividend yield %",
               "revenue_growth_pct": "Revenue growth %",
               "profit_growth_pct": "Profit growth %",
               "promoter_holding_pct": "Promoter holding %"}
    return special.get(key, key.replace("_", " ").strip().capitalize())

def labelled_rows(mapping: dict, skip=()) -> list[dict]:
    return [{"Metric": pretty_key(k), "Value": fmt_num(v) if isinstance(v, (int, float)) else (v if v is not None else "—")}
            for k, v in mapping.items() if k not in skip]

# Day 10: Fundamentals cards. Short chip names for empty fields, so a
# phone shows one small "Not filled yet" group instead of a long table
# of dashes that looks broken.
_FUND_SHORT = {"market_cap_cr": "Market cap", "pe": "P/E", "pb": "P/B",
               "roe_pct": "ROE", "roce_pct": "ROCE",
               "debt_equity": "Debt / equity",
               "dividend_yield_pct": "Dividend yield",
               "revenue_growth_pct": "Revenue growth",
               "profit_growth_pct": "Profit growth",
               "promoter_holding_pct": "Promoter holding"}


def _esc(value) -> str:
    return _html.escape(str(value), quote=True)


def fundamentals_cards_html(coverage: dict, fund: dict,
                            universe_size: int, pretty_date) -> str:
    """Day 10 Fundamentals tab cards (pure HTML, testable).

    Coverage card first (stocks, %, date, source). A filled promoter
    holding gets one clear card with a bar; 0 reads "No promoter
    group", never only "0". Other filled fields show as small rows.
    Empty fields group into one "Not filled yet" chip card. No number
    is invented: empty stays empty until a lawful source fills it."""
    stocks = int(coverage.get("stocks_with_fundamentals") or 0)
    pct = coverage.get("coverage_pct")
    pct_text = f"{pct}%" if pct is not None else "—"
    latest = coverage.get("latest_as_of")
    source = (fund.get("source") if fund.get("available") else "") or ""
    date_line = (f"As of {_esc(pretty_date(latest))}"
                 if latest else "No source-dated import yet")
    if source:
        date_line += f" · Source: {_esc(source)}"
    elif latest:
        date_line += " · Source-dated imports only"
    parts = [
        '<div class="ss-card ss-fund-coverage">'
        '<div class="ss-eyebrow ss-fund-eyebrow">Fundamentals coverage</div>'
        f'<div class="ss-fund-big">{stocks:,} '
        f'<span class="ss-fund-unit">{"stock" if stocks == 1 else "stocks"}</span> '
        f'<span class="ss-fund-pct">{_esc(pct_text)} of '
        f'{int(universe_size):,}</span></div>'
        f'<div class="ss-fund-meta">{date_line}</div></div>']
    if fund.get("is_demo"):
        parts.append('<div class="ss-card ss-fund-demo">Demo fundamentals '
                     '— illustrative only, not real ratios.</div>')
    fields = fund.get("fields") or {}
    planned = list(fund.get("planned_fields") or fields.keys())
    empty = []
    if fund.get("available"):
        promoter = fields.get("promoter_holding_pct")
        as_of = pretty_date(fund.get("as_of_date"))
        if promoter is None:
            empty.append("promoter_holding_pct")
        elif float(promoter) == 0:
            parts.append(
                '<div class="ss-card"><div class="ss-eyebrow">'
                'Promoter holding</div>'
                '<div class="ss-fund-big">No promoter group</div>'
                f'<div class="ss-fund-meta">The filing reports no '
                f'promoter group · {_esc(as_of)}</div></div>')
        else:
            width = max(0.0, min(100.0, float(promoter)))
            parts.append(
                '<div class="ss-card"><div class="ss-eyebrow">'
                'Promoter holding</div>'
                f'<div class="ss-fund-big">{float(promoter):.2f}%</div>'
                f'<div class="ss-fund-bar"><i style="width:{width:.2f}%">'
                '</i></div>'
                f'<div class="ss-fund-meta">Share held by promoters · '
                f'{_esc(as_of)}</div></div>')
        filled_rows = []
        for key in planned:
            if key == "promoter_holding_pct":
                continue
            value = fields.get(key)
            if value is None:
                empty.append(key)
            else:
                filled_rows.append(
                    f'<div class="ss-row"><div class="sym">'
                    f'{_esc(pretty_key(key))}</div>'
                    f'<div class="num">{_esc(fmt_num(value))}</div></div>')
        if filled_rows:
            parts.append('<div class="ss-card"><div class="ss-eyebrow">'
                         'Filled numbers</div><div class="ss-list">'
                         + "".join(filled_rows) + "</div></div>")
    else:
        empty = planned
        parts.append(
            '<div class="ss-empty"><div class="t">Fundamentals not '
            'imported for this stock yet</div><div class="b">StockSense '
            'does not invent ratios. Only covered stocks show numbers, '
            'with source and date.</div></div>')
    if empty:
        chips = "".join(
            f'<span class="ss-fund-chip">'
            f'{_esc(_FUND_SHORT.get(k, pretty_key(k)))}</span>'
            for k in empty)
        parts.append(
            '<div class="ss-card"><div class="ss-fund-title">'
            'Not filled yet</div><div class="ss-fund-meta">'
            'We do not guess these numbers. They stay empty until a '
            f'lawful source fills them.</div>'
            f'<div class="ss-fund-chips">{chips}</div></div>')
    return "".join(parts)
