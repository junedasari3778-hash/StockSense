import sys, tempfile, unittest
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocksense import analysis, db, news_pipeline, technicals
from stocksense.news_pipeline import Article, FixtureFetcher, run_ingestion
from stocksense.nse_universe import load_universe
from stocksense.sentiment import aggregate_evidence, detect_spike, score_headline

U = load_universe()
NOW = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)

def art(headline, link="https://example.com/a", source="wire",
        pub="2026-12-22T09:00:00+00:00"):
    return Article(headline, link, source, pub)

class Sentiment(unittest.TestCase):
    def test_score_and_explanation(self):
        s = score_headline("Reliance profit jumps sharply, growth beats estimates")
        self.assertEqual(s["label"], "Positive"); self.assertGreater(s["score"], 58)
        self.assertTrue(s["terms"]); self.assertIn("profit", s["explanation"])
        n = score_headline("Company denies fraud, no loss reported")
        self.assertNotEqual(n["label"], "Negative")  # negation handled
        self.assertEqual(score_headline("Board meeting scheduled")["label"], "Neutral")

    def test_confidence_single_headline_capped(self):
        one = aggregate_evidence([{"label": "Positive", "score": 90, "source": "a",
                                   "pub_date": NOW.isoformat(), "match_confidence": 0.97,
                                   "relevance": 1.0}], now=NOW)
        self.assertLessEqual(one["confidence"], 0.35)
        self.assertEqual(one["conclusion"], "Positive news tone")  # softened wording
        many = aggregate_evidence(
            [{"label": "Positive", "score": 80, "source": f"s{i % 4}",
              "pub_date": NOW.isoformat(), "match_confidence": 0.95, "relevance": 0.9}
             for i in range(20)], now=NOW)
        self.assertGreater(many["confidence"], one["confidence"])
        empty = aggregate_evidence([])
        self.assertFalse(empty["has_news"]); self.assertEqual(empty["score"], 50.0)

    def test_spike(self):
        self.assertTrue(detect_spike(6, [1, 0, 1, 2])["is_spike"])
        self.assertFalse(detect_spike(2, [1, 1, 1])["is_spike"])

class Ingestion(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.db = str(Path(self.dir.name) / "t.db")

    def tearDown(self): self.dir.cleanup()

    def test_publish_evidence_and_summary(self):
        r = run_ingestion(FixtureFetcher([
            art("Reliance Industries profit jumps"),
            art("TCS wins large deal, strong growth", "https://example.com/b"),
        ]), U, self.db, now=NOW)
        self.assertEqual(r["status"], "ok"); self.assertEqual(r["published"], 2)
        ev = news_pipeline.get_evidence("RELIANCE", self.db)
        self.assertEqual(len(ev), 1); self.assertEqual(ev[0]["label"], "Positive")
        self.assertTrue(ev[0]["explanation"])
        s = db.get_summary_or_default("RELIANCE", self.db)
        self.assertTrue(s["has_news"]); self.assertGreater(s["sentiment_score"], 50)
        self.assertEqual(len(news_pipeline.get_sentiment_history("RELIANCE", self.db)), 1)

    def test_dedupe_same_story_many_feeds(self):
        dup = art("Reliance Industries profit jumps")
        r = run_ingestion(FixtureFetcher([dup, dup,
            art("Reliance Industries profit jumps", source="other-feed")]),
            U, self.db, now=NOW)
        self.assertEqual(r["published"], 1)
        self.assertGreaterEqual(r["duplicates"], 1)
        # Re-running the same batch publishes nothing new.
        r2 = run_ingestion(FixtureFetcher([dup]), U, self.db, now=NOW)
        self.assertEqual(r2["published"], 0)
        self.assertEqual(len(news_pipeline.get_evidence("RELIANCE", self.db)), 1)

    def test_failed_fetch_preserves_last_known_good(self):
        run_ingestion(FixtureFetcher([art("Reliance Industries profit jumps")]),
                      U, self.db, now=NOW)
        r = run_ingestion(FixtureFetcher([], fail=True), U, self.db, now=NOW)
        self.assertEqual(r["status"], "failed")
        self.assertEqual(len(news_pipeline.get_evidence("RELIANCE", self.db)), 1)
        r = run_ingestion(FixtureFetcher([]), U, self.db, now=NOW)
        self.assertEqual(r["status"], "failed")
        self.assertTrue(db.get_summary_or_default("RELIANCE", self.db)["has_news"])
        self.assertEqual(news_pipeline.last_run(self.db)["status"], "failed")

    def test_unmatched_batch_preserves(self):
        run_ingestion(FixtureFetcher([art("Reliance Industries profit jumps")]),
                      U, self.db, now=NOW)
        r = run_ingestion(FixtureFetcher([art("Local cricket team wins match")]),
                          U, self.db, now=NOW)
        self.assertEqual(r["status"], "failed")
        self.assertEqual(len(news_pipeline.get_evidence("RELIANCE", self.db)), 1)

class Technicals(unittest.TestCase):
    def candles(self, closes):
        return [{"time": f"2026-01-{i+1:02d}", "open": c, "high": c * 1.01,
                 "low": c * 0.99, "close": c, "volume": 100000}
                for i, c in enumerate(closes)]

    def test_indicators(self):
        closes = [100 + i for i in range(60)]  # steady uptrend
        t = technicals.analyse(self.candles(closes))
        self.assertTrue(t["available"])
        self.assertGreater(t["sma_20"], t["sma_50"])
        self.assertEqual(t["rsi_14"], 100.0)
        self.assertIsNotNone(t["macd"]); self.assertIsNotNone(t["bollinger"]["upper"])
        self.assertGreater(t["range_position_pct"], 90)
        self.assertLessEqual(t["support"], t["last_close"])
        self.assertGreaterEqual(t["resistance"], t["last_close"])
        self.assertIsNotNone(t["returns_pct"]["1m"])

    def test_rsi_downtrend_and_short_data(self):
        t = technicals.analyse(self.candles([200 - i for i in range(40)]))
        self.assertEqual(t["rsi_14"], 0.0)
        self.assertFalse(technicals.analyse([])["available"])

    def test_backtest_guards_and_costs(self):
        closes = [100 + (i % 20) for i in range(120)]
        bt = technicals.backtest_sma_crossover(self.candles(closes), 5, 20)
        self.assertTrue(bt["available"]); self.assertIn("max_drawdown_pct", bt)
        self.assertFalse(technicals.backtest_sma_crossover(
            self.candles(closes), 30, 10)["available"])

class StockPageAndHome(unittest.TestCase):
    def test_every_stock_gets_page_and_honest_sections(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "t.db")
            run_ingestion(FixtureFetcher(news_pipeline.DEMO_ARTICLES), U, path, now=NOW)
            for sym in ("RELIANCE", "TCS", "ITC"):
                page = analysis.stock_page(sym, U, path)
                self.assertTrue(page["available"])
                self.assertTrue(page["chart"]["candles"])
                self.assertTrue(page["chart"]["is_demo"])  # labelled demo
                self.assertFalse(page["fundamental"]["available"])  # honest
                self.assertIn("news_momentum", page["scorecards"])
                self.assertTrue(page["risk"])
            page = analysis.stock_page("RELIANCE", U, path)
            self.assertTrue(page["news"]["evidence"])
            self.assertFalse(page["validation"]["available"])  # needs history
            self.assertFalse(analysis.stock_page("NOTREAL", U, path)["available"])

    def test_market_home(self):
        with tempfile.TemporaryDirectory() as d:
            path = str(Path(d) / "t.db")
            run_ingestion(FixtureFetcher(news_pipeline.DEMO_ARTICLES), U, path, now=NOW)
            home = analysis.market_home(U, path, sample=30)
            self.assertEqual(len(home["indices"]), 3)
            self.assertTrue(home["gainers"] and home["losers"])
            self.assertTrue(home["most_news"])
            self.assertTrue(home["sector_heatmap"])

if __name__ == "__main__":
    unittest.main()
