#!/usr/bin/env python3
"""Fetch official NSE equity + index constituent CSVs into data/.

Legitimate public NSE archive files; one request each, no scraping loops.
Respect NSE terms of use; redistribution rights are not assumed.
Usage: python scripts/fetch_nse_universe.py
"""
import hashlib
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "nse_equity.csv": "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv",
    "nifty500_constituents.csv": "https://nsearchives.nseindia.com/content/indices/ind_nifty500list.csv",
    "nifty50_constituents.csv": "https://nsearchives.nseindia.com/content/indices/ind_nifty50list.csv",
}

def main():
    for name, url in FILES.items():
        req = urllib.request.Request(url, headers={"User-Agent": "StockSense-college-project/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
        if b"SYMBOL" not in data[:500].upper():
            print(f"{name}: unexpected content, not saved", file=sys.stderr); return 1
        (ROOT / "data" / name).write_bytes(data)
        rows = data.decode("utf-8-sig", "replace").count("\n") - 1
        print(f"{name}: {rows} rows, sha256 {hashlib.sha256(data).hexdigest()[:16]}… "
              f"fetched {date.today().isoformat()} from {url}")
    print("Update data/README.md with the fetch date, then restart the app.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
