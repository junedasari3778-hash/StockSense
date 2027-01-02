"""Day 10: Fundamentals cards polish (look only, no new data)."""
import unittest
from pathlib import Path

from stocksense.ui_format import fundamentals_cards_html

ROOT = Path(__file__).resolve().parents[1]
COVERAGE = {"stocks_with_fundamentals": 10, "coverage_pct": 0.4,
            "latest_as_of": "2026-09-30"}
FIELDS = ["market_cap_cr", "pe", "pb", "roe_pct", "roce_pct",
          "debt_equity", "dividend_yield_pct", "revenue_growth_pct",
          "profit_growth_pct", "promoter_holding_pct"]


def fund(promoter):
    fields = {f: None for f in FIELDS}
    fields["promoter_holding_pct"] = promoter
    return {"available": True, "is_demo": False,
            "as_of_date": "2026-09-30",
            "source": "Exchange shareholding pattern filing quarter "
                      "ended 2026-09-30",
            "fields": fields}


def pretty(value):
    return {"2026-09-30": "30 Sep 2026"}.get(value, str(value))


class TestDay10Cards(unittest.TestCase):
    def test_reliance_card_coverage_promoter_grouped_empty(self):
        html = fundamentals_cards_html(COVERAGE, fund(50.44), 2657, pretty)
        self.assertIn("Fundamentals coverage", html)
        self.assertIn("10", html)
        self.assertIn("0.4% of 2,657", html)
        self.assertIn("30 Sep 2026", html)
        self.assertIn("Exchange shareholding pattern filing", html)
        self.assertIn("50.44%", html)
        self.assertIn("width:50.44%", html)
        self.assertIn("Not filled yet", html)
        self.assertIn("We do not guess these numbers", html)
        for chip in ("Market cap", "P/E", "P/B", "ROE", "ROCE",
                     "Debt / equity", "Dividend yield"):
            self.assertIn(chip, html)
        # No long dash table, no invented ratio values.
        self.assertNotIn("—", html)
        self.assertNotIn("<table", html)

    def test_zero_promoter_reads_no_promoter_group(self):
        html = fundamentals_cards_html(COVERAGE, fund(0), 2657, pretty)
        self.assertIn("No promoter group", html)
        self.assertNotIn("0.00%", html)
        self.assertNotIn("ss-fund-bar", html)

    def test_uncovered_stock_honest_empty(self):
        html = fundamentals_cards_html(
            COVERAGE, {"available": False, "planned_fields": FIELDS},
            2657, pretty)
        self.assertIn("Fundamentals not imported for this stock yet", html)
        self.assertIn("does not invent ratios", html)
        self.assertIn("Not filled yet", html)
        self.assertIn("Promoter holding", html)

    def test_source_is_escaped(self):
        bad = fund(50.44)
        bad["source"] = "<script>alert(1)</script>"
        html = fundamentals_cards_html(COVERAGE, bad, 2657, pretty)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)

    def test_app_wires_cards_and_keeps_sidebar_only(self):
        app = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("fundamentals_cards_html(coverage, fund", app)
        self.assertIn(".ss-fund-chip", app)
        # Day 10 removed the old fundamentals dash table only.
        self.assertNotIn('clean_table(labelled_rows(fund["fields"]))', app)


if __name__ == "__main__":
    unittest.main()
