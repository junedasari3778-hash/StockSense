"""Day 8: fundamentals CSV validator — bad rows rejected with reasons."""
import os
import tempfile
import unittest

from stocksense import providers

HEADER = ("symbol,as_of_date,market_cap_cr,pe,pb,roe_pct,roce_pct,"
          "debt_equity,dividend_yield_pct,revenue_growth_pct,"
          "profit_growth_pct,promoter_holding_pct,source\n")
GOOD = "RELIANCE,2026-12-22,1800000,28.5,2.1,10.1,12.0,0.4,0.5,8.0,6.0,50.3,user-supplied\n"


def row(**kw):
    base = dict(symbol="RELIANCE", as_of_date="2026-12-22", market_cap_cr="100",
                pe="20", pb="2", roe_pct="-5", roce_pct="", debt_equity="0.5",
                dividend_yield_pct="1", revenue_growth_pct="-10",
                profit_growth_pct="", promoter_holding_pct="50", source="src")
    base.update(kw)
    cols = HEADER.strip().split(",")
    return ",".join(base[c] for c in cols) + "\n"


class TestDay8Validator(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.td.name, "t.db")

    def tearDown(self):
        self.td.cleanup()

    def imp(self, *rows, **kw):
        return providers.import_fundamentals_csv_text(
            HEADER + "".join(rows), path=self.db, **kw)

    def test_good_row_imports_negative_roe_allowed(self):
        r = self.imp(GOOD, row(symbol="TCS"))
        self.assertEqual((r["imported"], r["skipped"], r["errors"]), (2, 0, []))

    def test_each_rejection_has_row_and_reason(self):
        bad = [
            row(symbol="EXAMPLE"),                    # not in NSE list
            row(symbol=""),                           # empty symbol
            row(as_of_date="31-12-2026"),             # wrong format
            row(as_of_date="hello"),                  # not a date
            row(as_of_date="2999-01-01"),             # future
            row(source=""),                           # source required
            row(pe="abc"),                            # wrong-typed number
            row(market_cap_cr="-5"),                  # negative market cap
            row(pe="-1"), row(pb="-1"), row(debt_equity="-0.1"),
            row(promoter_holding_pct="150"),          # above 100
            row(dividend_yield_pct="101"),            # above 100
            row(promoter_holding_pct="-1"),
        ]
        r = self.imp(GOOD, *bad)
        self.assertEqual(r["imported"], 1)
        self.assertEqual(r["skipped"], len(bad))
        self.assertEqual([e["row"] for e in r["errors"]],
                         list(range(3, 3 + len(bad))))
        self.assertTrue(all(e["reason"] for e in r["errors"]))

    def test_default_source_satisfies_source_rule(self):
        r = self.imp(row(source=""), source="import-name")
        self.assertEqual(r["imported"], 1)
        self.assertEqual(providers.get_fundamentals("RELIANCE", self.db)["source"],
                         "import-name")

    def test_template_has_no_importable_example(self):
        with open("data/templates/fundamentals_template.csv") as fh:
            text = fh.read()
        r = providers.import_fundamentals_csv_text(text, path=self.db)
        self.assertEqual((r["imported"], r["skipped"]), (0, 0))


if __name__ == "__main__":
    unittest.main()
