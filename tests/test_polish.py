"""Polish-phase tests: provider mapping/cache/fallback, RSS fixtures,
fundamentals import/coverage, UI formatting. All offline, no network."""
import os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stocksense import news_pipeline, providers
from stocksense.stock_data import (YFinanceProvider, get_chart_data,
                                   provider_from_name, yahoo_symbol)
from stocksense.ui_format import data_badge, fmt_inr, fmt_pct, labelled_rows


class FakeRow(dict):
    pass

class FakeHist:
    empty = False
    def iterrows(self):
        from datetime import datetime, timezone
        for i, close in enumerate([100.0, 101.0, 102.0]):
            ts = datetime(2026, 12, 20 + i, tzinfo=timezone.utc)
            yield ts, FakeRow(Open=close - 1, High=close + 1, Low=close - 2,
                              Close=close, Volume=1000)

class FakeTicker:
    calls = 0
    def __init__(self, symbol):
        self.symbol = symbol
    def history(self, period, interval, timeout=None):
        FakeTicker.calls += 1
        assert timeout == 7
        return FakeHist()

class TestYFinanceProvider(unittest.TestCase):
    def test_symbol_mapping(self):
        self.assertEqual(yahoo_symbol("RELIANCE"), "RELIANCE.NS")
        self.assertEqual(yahoo_symbol("^NSEI"), "^NSEI")
        self.assertEqual(yahoo_symbol("NIFTYBANK"), "^NSEBANK")
        self.assertEqual(yahoo_symbol("TCS.NS"), "TCS.NS")

    def test_mocked_provider_and_cache(self):
        FakeTicker.calls = 0
        now = [1000.0]
        provider = YFinanceProvider(timeout=7, cache_ttl=60,
                                    ticker_factory=FakeTicker,
                                    clock=lambda: now[0])
        data = get_chart_data("RELIANCE", "1M", provider=provider)
        self.assertEqual(data["provider"], "yfinance")
        self.assertEqual(data["data_kind"], "delayed")
        self.assertFalse(data["is_demo"])
        self.assertEqual(len(data["candles"]), 3)
        self.assertTrue(data["as_of"])
        get_chart_data("RELIANCE", "1M", provider=provider)
        self.assertEqual(FakeTicker.calls, 1)          # cache hit
        now[0] += 61
        get_chart_data("RELIANCE", "1M", provider=provider)
        self.assertEqual(FakeTicker.calls, 2)          # TTL expired

    def test_failure_falls_back_to_labelled_demo(self):
        def boom(symbol):
            raise ConnectionError("network down")
        provider = YFinanceProvider(ticker_factory=boom)
        data = get_chart_data("RELIANCE", "1M", provider=provider)
        self.assertTrue(data["fallback_used"])
        self.assertTrue(data["is_demo"])
        self.assertEqual(data["requested_provider"], "yfinance")
        self.assertIn("demo prices", data["fallback_reason"])
        self.assertEqual(data_badge(data)[0], "Demo fallback")

    def test_provider_from_name(self):
        self.assertEqual(provider_from_name("demo").name, "demo")
        self.assertEqual(provider_from_name("yfinance").name, "yfinance")
        with self.assertRaises(ValueError):
            provider_from_name("live-exchange-feed")


RSS_XML = b"""<?xml version="1.0"?>
<rss><channel><title>Feed</title>
<item><title>Reliance Industries profit jumps</title>
<link>https://example.com/a</link>
<pubDate>Mon, 22 Dec 2026 09:00:00 +0530</pubDate></item>
<item><title>TCS wins large deal</title>
<link>https://example.com/b</link>
<pubDate>Mon, 22 Dec 2026 10:00:00 +0530</pubDate></item>
</channel></rss>"""

class FakeResponse:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return RSS_XML

class TestRSSRefresh(unittest.TestCase):
    def test_rss_fetcher_named_feeds_and_errors(self):
        def opener(req, timeout=None):
            if "bad" in req.full_url:
                raise ConnectionError("feed down")
            return FakeResponse()
        fetcher = news_pipeline.RSSFetcher(
            feeds=[{"name": "Good Feed", "url": "https://example.com/rss"},
                   {"name": "Bad Feed", "url": "https://bad.example.com/rss"}],
            opener=opener)
        articles = fetcher.fetch()
        self.assertEqual(len(articles), 2)
        self.assertEqual(articles[0].source, "Good Feed")
        self.assertTrue(articles[0].pub_date)
        self.assertEqual(len(fetcher.last_errors), 1)
        self.assertEqual([r["ok"] for r in fetcher.feed_results], [True, False])

    def test_failed_refresh_preserves_last_known_good(self):
        with tempfile.TemporaryDirectory() as td:
            db_path = os.path.join(td, "t.db")
            ok = news_pipeline.run_ingestion(
                news_pipeline.FixtureFetcher(news_pipeline.DEMO_ARTICLES),
                path=db_path)
            self.assertEqual(ok["status"], "ok")
            before = news_pipeline.get_evidence("RELIANCE", db_path)
            self.assertTrue(before)
            failed = news_pipeline.run_ingestion(
                news_pipeline.FixtureFetcher([], fail=True), path=db_path)
            self.assertEqual(failed["status"], "failed")
            self.assertEqual(news_pipeline.get_evidence("RELIANCE", db_path),
                             before)


class TestFundamentalsPolish(unittest.TestCase):
    def test_import_text_and_coverage(self):
        with tempfile.TemporaryDirectory() as td:
            db_path = os.path.join(td, "t.db")
            text = ("symbol,as_of_date,market_cap_cr,pe,source\n"
                    "RELIANCE,2026-12-22,1800000,28.5,user-supplied\n"
                    ",2026-12-22,1,1,bad-row\n")
            report = providers.import_fundamentals_csv_text(
                text, path=db_path, source="fallback-source")
            self.assertEqual((report["imported"], report["skipped"]), (1, 1))
            got = providers.get_fundamentals("RELIANCE", db_path)
            self.assertTrue(got["available"])
            self.assertEqual(got["source"], "user-supplied")
            cov = providers.fundamentals_coverage(db_path, universe_size=2657)
            self.assertEqual(cov["stocks_with_fundamentals"], 1)
            self.assertEqual(cov["latest_as_of"], "2026-12-22")
            self.assertLess(cov["coverage_pct"], 1)


class TestUIFormat(unittest.TestCase):
    def test_formatting_and_badges(self):
        self.assertEqual(fmt_inr(1234.5), "₹1,234.50")
        self.assertEqual(fmt_inr(None), "—")
        self.assertEqual(fmt_pct(1.234), "+1.23%")
        self.assertEqual(fmt_pct(-2), "-2.00%")
        self.assertEqual(data_badge({"provider": "demo", "is_demo": True})[0],
                         "Demo prices")
        self.assertEqual(data_badge({"provider": "yfinance"})[0],
                         "Delayed · Yahoo Finance")
        rows = labelled_rows({"rsi_14": 57.93, "pe": None})
        self.assertEqual(rows[0], {"Metric": "RSI (14)", "Value": "57.93"})
        self.assertEqual(rows[1]["Value"], "—")


if __name__ == "__main__":
    unittest.main()
