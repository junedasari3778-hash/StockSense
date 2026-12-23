"""Phase 4 provider abstractions + CSV imports.

Fundamentals/events/IPO data must come from a lawful source the user
supplies (CSV import) — StockSense never fabricates ratios or dates.
Demo rows are always labelled is_demo=1. Templates in data/templates/.
"""
from __future__ import annotations

import csv
import io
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


def import_fundamentals_csv(csv_path, path=None, source="", is_demo=0) -> dict:
    """Import: symbol,as_of_date,market_cap_cr,pe,pb,roe_pct,roce_pct,
    debt_equity,dividend_yield_pct,revenue_growth_pct,profit_growth_pct,
    promoter_holding_pct[,source]"""
    db.init_db(path)
    imported = skipped = 0
    with open(csv_path, newline="", encoding="utf-8-sig") as fh, \
            db.get_connection(path) as conn:
        for row in csv.DictReader(fh):
            row = {(k or "").strip().lower(): (v or "").strip()
                   for k, v in row.items()}
            symbol, as_of = row.get("symbol", "").upper(), row.get("as_of_date", "")
            if not symbol or not as_of:
                skipped += 1
                continue
            values = [_float(row.get(f)) for f in FUNDAMENTAL_FIELDS]
            conn.execute(
                f"INSERT OR REPLACE INTO fundamentals (stock_ticker,as_of_date,"
                f"{','.join(FUNDAMENTAL_FIELDS)},source,is_demo) "
                f"VALUES ({','.join('?' * (len(FUNDAMENTAL_FIELDS) + 4))})",
                (symbol, as_of, *values, row.get("source") or source, is_demo))
            imported += 1
    return {"imported": imported, "skipped": skipped, "is_demo": is_demo}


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
    db.init_db(path)
    imported = skipped = 0
    with db.get_connection(path) as conn:
        for row in csv.DictReader(io.StringIO(text)):
            row = {(k or "").strip().lower(): (v or "").strip()
                   for k, v in row.items() if k}
            symbol, as_of = row.get("symbol", "").upper(), row.get("as_of_date", "")
            if not symbol or not as_of:
                skipped += 1
                continue
            values = [_float(row.get(f)) for f in FUNDAMENTAL_FIELDS]
            conn.execute(
                f"INSERT OR REPLACE INTO fundamentals (stock_ticker,as_of_date,"
                f"{','.join(FUNDAMENTAL_FIELDS)},source,is_demo) "
                f"VALUES ({','.join('?' * (len(FUNDAMENTAL_FIELDS) + 4))})",
                (symbol, as_of, *values, row.get("source") or source, is_demo))
            imported += 1
    return {"imported": imported, "skipped": skipped, "is_demo": is_demo}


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
