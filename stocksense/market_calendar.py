"""Market holiday calendar structure (Phase 4).

Holidays are data, not code: import the official NSE holiday list into
data/market_holidays.csv (date,name) each year. Until then only weekends
are modelled and that limitation is stated wherever market status shows.
Template: data/templates/market_holidays_template.csv
"""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOLIDAY_CSV = ROOT / "data" / "market_holidays.csv"
_cache: dict[str, str] | None = None


def load_holidays(path=None) -> dict[str, str]:
    global _cache
    if path is None and _cache is not None:
        return _cache
    p = Path(path) if path else HOLIDAY_CSV
    holidays: dict[str, str] = {}
    if p.exists():
        with open(p, newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                row = {(k or "").strip().lower(): (v or "").strip()
                       for k, v in row.items()}
                if row.get("date"):
                    holidays[row["date"][:10]] = row.get("name") or "Market holiday"
    if path is None:
        _cache = holidays
    return holidays


def holiday_on(day: date, path=None) -> str | None:
    return load_holidays(path).get(day.isoformat())


def calendar_status(path=None) -> dict:
    holidays = load_holidays(path)
    return {"holidays_loaded": len(holidays),
            "note": ("Official holiday CSV loaded." if holidays else
                     "No holiday CSV loaded — weekends only. Import the official "
                     "NSE holiday list to data/market_holidays.csv.")}
