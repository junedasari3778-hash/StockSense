"""Day 6: Methodology simple-English rewrite with real formulas."""
import unittest
from pathlib import Path

from stocksense import methodology

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "app.py").read_text(encoding="utf-8")
TEXT = methodology.methodology_text()
FLAT = " ".join(TEXT.split())


class TestMethodologyDay6(unittest.TestCase):
    def test_sections_and_date(self):
        heads = [h for h, _ in methodology.methodology_sections()]
        self.assertEqual(heads[0], "The 30-second answer")
        self.assertIn("The 4 scores — real formulas", heads)
        self.assertEqual(methodology.LAST_UPDATED, "29 December 2026")
        self.assertIn("Last updated: 29 December 2026", TEXT)

    def test_real_formulas_present(self):
        for phrase in ("halves every 5 days", "capped at 35%",
                       "Starts at 50", "SMA 20 vs SMA 50",
                       "maximum ±25", "(RSI − 50) × 0.3",
                       "100 − yearly volatility",
                       "÷ 5,000, capped at 100",
                       "no score, not zero"):
            self.assertIn(phrase, FLAT)

    def test_honest_limits_no_advice(self):
        for phrase in ("not investment advice", "no buy or sell advice",
                       "demo", "Delayed Yahoo Finance", "not live",
                       "2,657", "shared guest space", "not private",
                       "at least 10 days"):
            self.assertIn(phrase, FLAT)
        # No advice-shaped promises
        for banned in ("you should buy", "you should sell",
                       "guaranteed profit", "price target of"):
            self.assertNotIn(banned, FLAT.lower())

    def test_outdated_accounts_line_gone(self):
        self.assertNotIn("Local accounts are college-grade", TEXT)
        self.assertNotIn("managed sessions", TEXT)

    def test_page_under_learn_sidebar_preserved(self):
        self.assertIn('"Events & IPO", "Methodology",', SRC)
        self.assertIn('elif page == "Methodology":', SRC)
        self.assertIn("methodology.methodology_sections()", SRC)
        self.assertIn("methodology.LAST_UPDATED", SRC)
        self.assertIn("stocksense-autoclose", SRC)


if __name__ == "__main__":
    unittest.main()
