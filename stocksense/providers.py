"""Phase 4 provider abstractions + CSV imports.

Fundamentals/events/IPO data must come from a lawful source the user
supplies (CSV import) — StockSense never fabricates ratios or dates.
Demo rows are always labelled is_demo=1. Templates in data/templates/.
"""
from __future__ import annotations

import csv
import io
import math
from datetime import date
from pathlib import Path

from . import db, features
from .security import safe_url

FUNDAMENTAL_FIELDS = ["market_cap_cr", "pe", "pb", "roe_pct", "roce_pct",
                      "debt_equity", "dividend_yield_pct",
                      "revenue_growth_pct", "profit_growth_pct",
                      "promoter_holding_pct"]


def _float(v):
    try:
        return float(str(v).replace(",", "").strip()) if str(v).strip() else None
    except ValueError:
        return None


# Day 8: shared fundamentals CSV validator (file + uploaded text).
_NON_NEGATIVE = {"market_cap_cr", "pe", "pb", "debt_equity"}
_PCT_0_100 = {"promoter_holding_pct", "dividend_yield_pct"}
# roe/roce/growth may be negative: no fake block.


def _valid_symbols():
    from .nse_universe import default_universe
    return set(default_universe().by_symbol)


def validate_fundamentals_row(row, default_source="", today=None,
                              valid_symbols=None):
    """Return (clean_dict, None) or (None, simple_reason)."""
    symbol = (row.get("symbol") or "").strip().upper()
    if not symbol:
        return None, "symbol is empty"
    symbols = valid_symbols if valid_symbols is not None else _valid_symbols()
    if symbol not in symbols:
        return None, f"symbol {symbol} is not in the NSE list"
    as_of = (row.get("as_of_date") or "").strip()
    try:
        parsed = date.fromisoformat(as_of)
        if parsed.isoformat() != as_of:
            raise ValueError
    except ValueError:
        return None, "as_of_date must be a real date like 2026-12-31"
    if parsed > (today or date.today()):
        return None, "as_of_date is in the future"
    source = (row.get("source") or "").strip() or (default_source or "").strip()
    if not source:
        return None, "source is required"
    values = []
    for field in FUNDAMENTAL_FIELDS:
        raw = (row.get(field) or "").strip()
        if not raw:
            values.append(None)
            continue
        try:
            value = float(raw.replace(",", ""))
        except ValueError:
            return None, f"{field} must be a number, got {raw!r}"
        if not math.isfinite(value):
            return None, f"{field} must be a finite number"
        if field in _NON_NEGATIVE and value < 0:
            return None, f"{field} cannot be negative"
        if field in _PCT_0_100 and not 0 <= value <= 100:
            return None, f"{field} must be between 0 and 100"
        values.append(value)
    return {"symbol": symbol, "as_of_date": as_of, "values": values,
            "source": source}, None


def _import_fundamentals_rows(rows, path, source, is_demo):
    db.init_db(path)
    imported = skipped = 0
    errors = []
    symbols = _valid_symbols()
    with db.get_connection(path) as conn:
        for line_no, raw_row in enumerate(rows, start=2):  # line 1 = header
            row = {(k or "").strip().lower(): (v or "").strip()
                   for k, v in raw_row.items() if k}
            if not any(row.values()):
                continue
            clean, reason = validate_fundamentals_row(
                row, default_source=source, valid_symbols=symbols)
            if reason:
                skipped += 1
                errors.append({"row": line_no, "reason": reason})
                continue
            conn.execute(
                f"INSERT OR REPLACE INTO fundamentals (stock_ticker,as_of_date,"
                f"{','.join(FUNDAMENTAL_FIELDS)},source,is_demo) "
                f"VALUES ({','.join('?' * (len(FUNDAMENTAL_FIELDS) + 4))})",
                (clean["symbol"], clean["as_of_date"], *clean["values"],
                 clean["source"], is_demo))
            imported += 1
    return {"imported": imported, "skipped": skipped, "errors": errors,
            "is_demo": is_demo}


def import_fundamentals_csv(csv_path, path=None, source="", is_demo=0) -> dict:
    """Import: symbol,as_of_date,market_cap_cr,pe,pb,roe_pct,roce_pct,
    debt_equity,dividend_yield_pct,revenue_growth_pct,profit_growth_pct,
    promoter_holding_pct[,source]. Bad rows are rejected with row + reason."""
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        return _import_fundamentals_rows(csv.DictReader(fh), path, source,
                                         is_demo)


def get_fundamentals(symbol, path=None) -> dict:
    db.init_db(path)
    with db.get_connection(path) as conn:
        row = conn.execute(
            "SELECT * FROM fundamentals WHERE stock_ticker=? "
            "ORDER BY as_of_date DESC LIMIT 1", (symbol.upper(),)).fetchone()
    if not row:
        return {"available": False, "symbol": symbol.upper(),
                "reason": "No fundamentals imported for this stock yet. Import a "
                          "lawful CSV (data/templates/fundamentals_template.csv) "
                          "with as-of dates — StockSense does not fabricate ratios.",
                "planned_fields": FUNDAMENTAL_FIELDS}
    d = dict(row)
    return {"available": True, "symbol": symbol.upper(), "as_of_date": d["as_of_date"],
            "source": d["source"], "is_demo": bool(d["is_demo"]),
            "fields": {f: d[f] for f in FUNDAMENTAL_FIELDS},
            "note": ("DEMO fundamentals — illustrative only." if d["is_demo"]
                     else f"As of {d['as_of_date']}, source: {d['source'] or 'user import'}.")}


def import_events_csv(csv_path, path=None, is_demo=0) -> dict:
    """Import: symbol,event_type,title,event_date,source"""
    imported = skipped = 0
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            row = {(k or "").strip().lower(): (v or "").strip()
                   for k, v in row.items()}
            if not row.get("title") or not row.get("event_date"):
                skipped += 1
                continue
            features.add_event(row["title"], row["event_date"],
                               row.get("event_type") or "results",
                               row.get("symbol", ""), row.get("source", ""),
                               is_demo=is_demo, path=path)
            imported += 1
    return {"imported": imported, "skipped": skipped, "is_demo": is_demo}


def import_ipos_csv(csv_path, path=None, is_demo=0) -> dict:
    """Import: company_name,symbol,open_date,close_date,price_band,lot_size,exchange,source"""
    imported = skipped = 0
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            row = {(k or "").strip().lower(): (v or "").strip()
                   for k, v in row.items()}
            if not row.get("company_name"):
                skipped += 1
                continue
            lot = _float(row.get("lot_size"))
            features.add_ipo(row["company_name"], row.get("symbol", ""),
                             row.get("open_date", ""), row.get("close_date", ""),
                             row.get("price_band", ""),
                             int(lot) if lot else None,
                             row.get("exchange") or "NSE",
                             row.get("source", ""), is_demo=is_demo, path=path)
            imported += 1
    return {"imported": imported, "skipped": skipped, "is_demo": is_demo}


class CSVFundamentalsProvider:
    """Provider interface: swap in a licensed API later without UI changes."""
    name = "csv-import"

    def fundamentals(self, symbol, path=None):
        return get_fundamentals(symbol, path)


def provenance_label(provider_name: str, is_demo: bool, generated_at: str = "") -> str:
    base = {"demo": "Demo data — not real prices",
            "yfinance": "Delayed data via Yahoo Finance — not real-time, "
                        "prototype only"}.get(provider_name, provider_name)
    return base + (f" · generated {generated_at}" if generated_at else "")


def import_fundamentals_csv_text(text, path=None, source="", is_demo=0) -> dict:
    """Same as import_fundamentals_csv but from uploaded text (UI upload)."""
    return _import_fundamentals_rows(csv.DictReader(io.StringIO(text)), path,
                                     source, is_demo)


TOP10_SYMBOLS = ["RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "INFY",
                 "SBIN", "BHARTIARTL", "ITC", "LT", "HINDUNILVR"]


def fundamentals_completeness(csv_path, expected=TOP10_SYMBOLS) -> dict:
    """Day 9: honest completeness report for a collection CSV.

    Counts rows present, source/date present, filled fields per stock,
    and Day 8 validator errors (row number + reason). Empty fields are
    reported as empty — never filled with a guess."""
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        raw_rows = list(csv.DictReader(fh))
    symbols = _valid_symbols()
    per_stock, errors, seen = {}, [], []
    for line_no, raw in enumerate(raw_rows, start=2):
        row = {(k or "").strip().lower(): (v or "").strip()
               for k, v in raw.items() if k}
        if not any(row.values()):
            continue
        symbol = row.get("symbol", "").upper()
        seen.append(symbol)
        filled = [f for f in FUNDAMENTAL_FIELDS if row.get(f)]
        per_stock[symbol] = {"filled": len(filled),
                             "filled_fields": filled,
                             "empty_fields": [f for f in FUNDAMENTAL_FIELDS
                                              if not row.get(f)],
                             "source": row.get("source", ""),
                             "as_of_date": row.get("as_of_date", "")}
        _, reason = validate_fundamentals_row(row, valid_symbols=symbols)
        if reason:
            errors.append({"row": line_no, "symbol": symbol,
                           "reason": reason})
    return {"expected": list(expected), "present": seen,
            "missing": [s for s in expected if s not in seen],
            "extra": [s for s in seen if s not in expected],
            "rows": len(seen), "per_stock": per_stock,
            "total_filled": sum(v["filled"] for v in per_stock.values()),
            "total_fields": len(seen) * len(FUNDAMENTAL_FIELDS),
            "errors": errors}


def fundamentals_coverage(path=None, universe_size=None) -> dict:
    """Coverage status so the UI can be honest about how much is imported."""
    db.init_db(path)
    with db.get_connection(path) as conn:
        row = conn.execute(
            "SELECT COUNT(DISTINCT stock_ticker), COUNT(*), "
            "SUM(is_demo), MAX(as_of_date) FROM fundamentals").fetchone()
    stocks, rows, demo_rows, latest = row[0] or 0, row[1] or 0, row[2] or 0, row[3]
    return {"stocks_with_fundamentals": stocks, "rows": rows,
            "demo_rows": demo_rows, "latest_as_of": latest,
            "universe_size": universe_size,
            "coverage_pct": (round(stocks / universe_size * 100, 1)
                             if universe_size else None)}
