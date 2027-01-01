"""Day 9 completeness check: python scripts/check_fundamentals_top10.py
Prints simple report. Empty = not verified yet, never guessed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocksense.providers import fundamentals_completeness

if __name__ == "__main__":
    path = Path(__file__).resolve().parents[1] / "data" / "fundamentals_top10.csv"
    r = fundamentals_completeness(path)
    print(f"Rows: {r['rows']}/10  Missing: {r['missing'] or 'none'}  "
          f"Extra: {r['extra'] or 'none'}")
    print(f"Filled fields: {r['total_filled']}/{r['total_fields']}")
    for symbol, info in r["per_stock"].items():
        print(f"{symbol}: {info['filled']}/10 filled "
              f"({', '.join(info['filled_fields']) or 'none'}) "
              f"as_of {info['as_of_date']} source: {info['source']}")
    print("Validator errors:", r["errors"] or "none")
