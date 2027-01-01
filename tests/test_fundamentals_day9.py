"""Day 9: top-10 fundamentals collection workflow."""
import csv
import tempfile
import unittest
from pathlib import Path

from stocksense import providers

ROOT = Path(__file__).resolve().parents[1]
TOP10 = ROOT / "data" / "fundamentals_top10.csv"


class TestDay9(unittest.TestCase):
    def test_ten_symbols_all_in_nifty50(self):
        with open(ROOT / "data" / "nifty50_constituents.csv",
                  encoding="utf-8-sig") as fh:
            nifty = {r["Symbol"].strip().upper()
                     for r in csv.DictReader(fh) if r.get("Symbol")}
        for symbol in providers.TOP10_SYMBOLS:
            self.assertIn(symbol, nifty)

    def test_completeness_honest(self):
        r = providers.fundamentals_completeness(TOP10)
        self.assertEqual(r["rows"], 10)
        self.assertEqual(r["missing"], [])
        self.assertEqual(r["extra"], [])
        self.assertEqual(r["errors"], [])
        # Only promoter holding verified tonight: 1/10 fields per stock.
        self.assertEqual(r["total_filled"], 10)
        for info in r["per_stock"].values():
            self.assertEqual(info["filled_fields"], ["promoter_holding_pct"])
            self.assertTrue(info["source"])
            self.assertEqual(info["as_of_date"], "2026-09-30")

    def test_no_row_without_source_or_date_passes(self):
        for bad in ("RELIANCE,2026-09-30,,,,,,,,,,50.44,\n",
                    "RELIANCE,,,,,,,,,,,50.44,Some source\n"):
            header = ("symbol,as_of_date,market_cap_cr,pe,pb,roe_pct,"
                      "roce_pct,debt_equity,dividend_yield_pct,"
                      "revenue_growth_pct,profit_growth_pct,"
                      "promoter_holding_pct,source\n")
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "bad.csv"
                path.write_text(header + bad, encoding="utf-8")
                r = providers.fundamentals_completeness(path)
                self.assertEqual(len(r["errors"]), 1)

    def test_import_via_day8_validator(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "t.db")
            report = providers.import_fundamentals_csv(TOP10, path=db_path)
            self.assertEqual(report["imported"], 10)
            self.assertEqual(report["skipped"], 0)
            coverage = providers.fundamentals_coverage(
                path=db_path, universe_size=2657)
            self.assertEqual(coverage["stocks_with_fundamentals"], 10)
            self.assertEqual(coverage["coverage_pct"], 0.4)
            got = providers.get_fundamentals("RELIANCE", path=db_path)
            self.assertTrue(got["available"])
            self.assertEqual(got["fields"]["promoter_holding_pct"], 50.44)
            self.assertIsNone(got["fields"]["pe"])  # empty, not guessed


if __name__ == "__main__":
    unittest.main()
