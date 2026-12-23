import csv, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocksense import db
from stocksense.nse_universe import load_universe, match_stocks, normalize_text, clean_company_name
from stocksense.security import escape_html, safe_url
from stocksense.stock_data import TIMEFRAMES, get_chart_data, is_market_open, IST

U = load_universe()
def syms(h): return [m.symbol for m in match_stocks(h, U)]

class Matching(unittest.TestCase):
    def test_full_nse_universe(self):
        # Phase 4: official NSE CSV in data/ -> full universe, not fallback.
        self.assertGreater(len(U), 2000)
        self.assertIn("nse_equity.csv", U.source)
    def test_fallback_187(self):
        fb = load_universe("/nonexistent/path.csv")
        self.assertEqual(len(fb), 187)
    def test_no_substring_false_positives(self):
        self.assertNotIn("HINDUNILVR", syms("HULU launches in India"))
        self.assertNotIn("SAIL", syms("Sailboat race held in Mumbai"))
        self.assertNotIn("UPL", syms("UPLift for markets today"))
        self.assertNotIn("NYKAA", syms("FSSAI issues notice to food firms"))
    def test_ambiguity_longest_wins(self):
        self.assertEqual(syms("SBI Cards profit rises"), ["SBICARD"])
        self.assertEqual(syms("LIC Housing Finance results today"), ["LICHSGFIN"])
        self.assertIn("LICI", syms("LIC profit rises"))
        self.assertIn("SBIN", syms("State Bank of India profit rises"))
    def test_both_mentions_kept(self):
        self.assertEqual(set(syms("SBI Cards and State Bank of India rally")),
                         {"SBICARD", "SBIN"})
    def test_itc(self):
        # ITC Hotels is its own NSE listing now: longest alias wins.
        self.assertEqual(syms("ITC hotels demerger update"), ["ITCHOTELS"])
        self.assertIn("ITC", syms("ITC demerger update"))
        self.assertIn("ITC", syms("ITC Limited Q3 results"))
    def test_confidence(self):
        m = match_stocks("Reliance Industries profit jumps", U)
        self.assertTrue(m and 0 < m[0].confidence <= 1 and m[0].relevance > 0)
    def test_search(self):
        self.assertEqual(U.search("RELIANCE")[0].symbol, "RELIANCE")
        self.assertTrue(any(s.symbol == "TCS" for s in U.search("tata consultancy")))
    def test_normalize(self):
        self.assertEqual(normalize_text("Larsen & Toubro Ltd."), "larsen and toubro ltd")
        self.assertEqual(clean_company_name("Reliance Industries Limited"), "reliance industries")
    def test_csv_loader(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "nse.csv"
            with open(p, "w", newline="") as f:
                w = csv.writer(f); w.writerow(["SYMBOL", "NAME OF COMPANY", "ISIN NUMBER", "SERIES"])
                w.writerow(["TESTCO", "Test Company Limited", "INE000A01001", "EQ"])
                w.writerow(["RELIANCE", "Reliance Industries Limited", "INE002A01018", "EQ"])
            u = load_universe(p)
            self.assertEqual(len(u), 2)
            self.assertEqual(u.get("TESTCO").isin, "INE000A01001")
            self.assertIn("RELIANCE", [m.symbol for m in match_stocks("Reliance profit rises", u)])

class Db(unittest.TestCase):
    def test_helpers(self):
        with tempfile.TemporaryDirectory() as d:
            p = str(Path(d) / "t.db"); db.init_db(p)
            self.assertFalse(db.has_any_summary(path=p))
            dflt = db.get_summary_or_default("RELIANCE", p)
            self.assertFalse(dflt["has_news"]); self.assertEqual(dflt["sentiment_score"], 50.0)
            db.upsert_summary("RELIANCE", 3, 1, 1, 72, "Positive", path=p)
            self.assertTrue(db.has_any_summary(path=p))
            self.assertTrue(db.has_any_summary("RELIANCE", p))
            self.assertFalse(db.has_any_summary("TCS", p))
            s = db.get_summary_or_default("RELIANCE", p)
            self.assertTrue(s["has_news"]); self.assertEqual(s["article_count"], 5)

class MarketAndChart(unittest.TestCase):
    def test_market_hours(self):
        mon = datetime(2026, 12, 21, 10, 0, tzinfo=IST)   # Monday
        sat = datetime(2026, 12, 26, 10, 0, tzinfo=IST)   # Saturday
        self.assertTrue(is_market_open(mon)); self.assertFalse(is_market_open(sat))
        self.assertFalse(is_market_open(mon.replace(hour=9, minute=14)))
        self.assertTrue(is_market_open(mon.replace(hour=9, minute=15)))
        self.assertFalse(is_market_open(mon.replace(hour=15, minute=30)))
    def test_timeframes_offline(self):
        for tf in ["1D", "5D", "1M", "3M", "6M", "1Y", "5Y"]:
            c = get_chart_data("RELIANCE", tf)
            self.assertEqual(c["timeframe"], tf); self.assertTrue(c["is_demo"])
            self.assertTrue(c["candles"]); self.assertIn("close", c["candles"][0])
        self.assertEqual(set(TIMEFRAMES), {"1D", "5D", "1M", "3M", "6M", "1Y", "5Y"})
        with self.assertRaises(ValueError): get_chart_data("RELIANCE", "2Y")

class Security(unittest.TestCase):
    def test_escape(self):
        self.assertEqual(escape_html("<script>x</script>"), "&lt;script&gt;x&lt;/script&gt;")
        self.assertEqual(safe_url("javascript:alert(1)"), "#")
        self.assertTrue(safe_url("https://example.com/a").startswith("https://"))

if __name__ == "__main__":
    unittest.main()
