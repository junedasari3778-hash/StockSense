"""Pure formatting helpers for the Streamlit UI (testable, no Streamlit)."""
from __future__ import annotations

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
