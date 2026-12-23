#!/usr/bin/env python3
"""Import lawful CSV data. Usage:
  python scripts/import_data.py fundamentals data/my_fundamentals.csv --source "provider name"
  python scripts/import_data.py events data/my_events.csv
  python scripts/import_data.py ipos data/my_ipos.csv
Templates: data/templates/. Add --demo to label rows as demo."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocksense import providers

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["fundamentals", "events", "ipos"])
    ap.add_argument("csv_path")
    ap.add_argument("--source", default="")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    fn = {"fundamentals": providers.import_fundamentals_csv,
          "events": providers.import_events_csv,
          "ipos": providers.import_ipos_csv}[args.kind]
    kwargs = {"is_demo": 1 if args.demo else 0}
    if args.kind == "fundamentals":
        kwargs["source"] = args.source
    print(fn(args.csv_path, **kwargs))
