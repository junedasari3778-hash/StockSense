import sys, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocksense import features, news_pipeline
from stocksense.news_pipeline import FixtureFetcher, run_ingestion
from stocksense.nse_universe import load_universe

U = load_universe()
NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)

class Phase3(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.db = str(Path(self.dir.name) / "t.db")
        run_ingestion(FixtureFetcher(news_pipeline.DEMO_ARTICLES), U, self.db, now=NOW)

    def tearDown(self): self.dir.cleanup()

    def test_screener_filters_columns_csv_saved(self):
        rows = features.screener_rows(U, self.db, limit=40)
        self.assertEqual(len(rows), 40)
        filtered = features.apply_screen(rows, {"rsi_14": {"min": 0, "max": 100},
                                                "articles": {"min": 1}})
        self.assertTrue(all(r["articles"] >= 1 for r in filtered))
        csv_text = features.rows_to_csv(rows, ["symbol", "rsi_14", "bogus"])
        self.assertTrue(csv_text.startswith("symbol,rsi_14"))
        self.assertEqual(len(csv_text.strip().splitlines()), 41)
        saved = features.save_screen("my screen", {"rsi_14": {"max": 70}},
                                     ["symbol", "rsi_14"], self.db)
        self.assertEqual(saved["filters"]["rsi_14"]["max"], 70)
        self.assertEqual(len(features.list_saved_screens(self.db)), 1)
        features.delete_saved_screen("my screen", self.db)
        self.assertEqual(features.list_saved_screens(self.db), [])

    def test_multiple_watchlists(self):
        a = features.create_watchlist("Long term", self.db)
        b = features.create_watchlist("Watch news", self.db)
        features.watchlist_add(a["id"], "RELIANCE", path=self.db)
        features.watchlist_add(a["id"], "RELIANCE", path=self.db)  # idempotent
        features.watchlist_add(b["id"], "TCS", path=self.db)
        lists = {w["name"]: w["items"] for w in features.list_watchlists(self.db)}
        self.assertEqual(lists, {"Long term": 1, "Watch news": 1})
        items = features.watchlist_items(a["id"], U, self.db)
        self.assertEqual(items[0]["symbol"] if "symbol" in items[0] else
                         items[0]["stock_ticker"], "RELIANCE")
        self.assertIsNotNone(items[0]["last_close"])
        features.watchlist_remove(a["id"], "RELIANCE", self.db)
        self.assertEqual(features.watchlist_items(a["id"], U, self.db), [])

    def test_alerts_evaluate(self):
        features.create_alert("RELIANCE", "price_above", 1, self.db)      # will hit
        features.create_alert("RELIANCE", "price_below", 1, self.db)      # won't
        features.create_alert("RELIANCE", "sentiment_above", 50, self.db)  # demo news +
        with self.assertRaises(ValueError):
            features.create_alert("RELIANCE", "buy_now", 1, self.db)
        triggered = features.evaluate_alerts(self.db)
        kinds = {t["kind"] for t in triggered}
        self.assertIn("price_above", kinds)
        self.assertNotIn("price_below", kinds)
        self.assertIn("sentiment_above", kinds)
        self.assertTrue(all(t["message"] for t in triggered))

    def test_portfolio_analysis(self):
        features.portfolio_add("RELIANCE", 10, 1000, "2026-01-01", self.db)
        features.portfolio_add("TCS", 5, 2000, "2026-01-01", self.db)
        p = features.portfolio_analysis(U, self.db)
        self.assertEqual(p["invested"], 20000)
        self.assertEqual(len(p["holdings"]), 2)
        self.assertAlmostEqual(sum(h["weight_pct"] for h in p["holdings"]), 100, delta=0.2)
        # Phase 4: sector enrichment from NIFTY 500 constituents.
        self.assertTrue(p["sector_exposure_pct"])
        self.assertNotIn("Unclassified", p["sector_exposure_pct"])
        features.portfolio_remove(p["holdings"][0]["id"], self.db)
        self.assertEqual(len(features.portfolio_analysis(U, self.db)["holdings"]), 1)

    def test_events_ipos_demo_labelled(self):
        self.assertTrue(features.seed_demo_events_ipos(self.db)["seeded"])
        self.assertFalse(features.seed_demo_events_ipos(self.db)["seeded"])
        events, ipos = features.list_events(self.db), features.list_ipos(self.db)
        self.assertTrue(events and all(e["is_demo"] for e in events))
        self.assertTrue(ipos and all(i["is_demo"] for i in ipos))

    def test_pdf_snapshot(self):
        pdf = features.pdf_stock_snapshot("RELIANCE", U, self.db)
        self.assertTrue(pdf.startswith(b"%PDF-1.4"))
        self.assertIn(b"RELIANCE", pdf)
        self.assertIn(b"not investment advice", pdf)

    def test_scorecards_transparent(self):
        from stocksense import analysis
        page = analysis.stock_page("RELIANCE", U, self.db)
        for card in page["scorecards"].values():
            self.assertIn("formula", card); self.assertIn("inputs", card)

if __name__ == "__main__":
    unittest.main()
