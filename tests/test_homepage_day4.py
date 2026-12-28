"""Day 4 (2026-12-27) homepage v2: approved prototype, real sample."""
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "app.py").read_text()


def _helpers():
    start = SRC.index("def market_status_label")
    end = SRC.index("def badge_html")
    ns = {}
    exec(SRC[start:end], ns)
    return ns


class HomepageDay4(unittest.TestCase):
    def test_hero_trust_strip_and_three_cards(self):
        self.assertIn("Understand Indian stocks", SRC)
        self.assertIn("before you decide.", SRC)
        self.assertIn("news sentiment with", SRC)
        self.assertIn("score that explains itself", SRC)
        for text in ("NSE stocks", "No sign-up", "News shown as evidence",
                     "Analysis only", "Universe", "Sign-up", "None",
                     "Start analysing instantly", "Scores", "Explained",
                     "Evidence shown, not hidden", "ss-home-cards",
                     "ss-trust"):
            self.assertIn(text, SRC)

    def test_live_market_label_never_fixed_prototype_date(self):
        ns = _helpers()
        sunday = datetime(2026, 12, 27, 16, 51,
                          tzinfo=ZoneInfo("Asia/Kolkata"))
        self.assertEqual(
            ns["market_status_label"](sunday, False),
            "Market closed · Sunday 27 Dec 2026 · 4:51 pm IST")
        monday = datetime(2026, 12, 28, 10, 5,
                          tzinfo=ZoneInfo("Asia/Kolkata"))
        self.assertEqual(
            ns["market_status_label"](monday, True),
            "Market open · Monday 28 Dec 2026 · 10:05 am IST")
        home = SRC[SRC.index('if page == "Market Home":'):]
        self.assertIn("market_status_label(ist_now(), is_market_open())",
                      home)
        self.assertNotIn("24 DEC 2026", SRC)
        self.assertNotIn("Score 72", SRC)

    def test_sample_is_real_computed_same_as_stock_page(self):
        from stocksense import analysis, db, technicals
        from stocksense.stock_data import get_chart_data
        sample = analysis.homepage_sample("RELIANCE")
        self.assertTrue(sample["available"])
        self.assertEqual(sample["security"]["symbol"], "RELIANCE")
        # recompute independently the way the stock page does
        chart = get_chart_data("RELIANCE", "3M")
        tech = technicals.analyse(chart["candles"])
        summary = db.get_summary_or_default("RELIANCE")
        expected = analysis.scorecards(summary, tech)
        for name in ("technical_trend", "risk", "liquidity",
                     "news_momentum"):
            self.assertEqual(sample["scorecards"][name]["score"],
                             expected[name]["score"], name)
        self.assertEqual(sample["technical"]["last_close"],
                         tech["last_close"])
        self.assertEqual(len(sample["closes"]), len(chart["candles"]))
        # honest labels: demo by default, source + dates present
        self.assertTrue(sample["chart"]["is_demo"])
        self.assertIn("Demo data", sample["chart"]["delay_label"])
        self.assertTrue(sample["chart"]["as_of"])
        self.assertTrue(sample["chart"]["generated_at"])
        self.assertIn("same computation as the stock page",
                      sample["source"])
        # no evidence -> no invented headline/news score
        if sample["news"]["article_count"] == 0:
            self.assertIsNone(sample["news"]["top_headline"])
            self.assertIsNone(
                sample["scorecards"]["news_momentum"]["score"])
        else:
            top = sample["news"]["top_headline"]
            self.assertTrue(top["headline"])
            self.assertTrue(top["source"])
            self.assertTrue(top["published_at"])

    def test_sample_card_rendering_and_buttons(self):
        for text in ("Real computed sample", "same analysis as stock page",
                     "Open sample", "How scoring works",
                     "ss_home_open_sample", "ss_home_how_scoring",
                     'args=("RELIANCE", True)',
                     'args=("Methodology",)',
                     "no evidence yet", "no news score is invented",
                     "badge_html(_chart)", "pretty_date(_chart"):
            self.assertIn(text, SRC)
        # primary button normal size, not full-width oversized on phone
        self.assertIn(".st-key-ss_home_open_sample button", SRC)
        self.assertIn("min-height:42px", SRC)
        home = SRC[SRC.index('if page == "Market Home":'):
                   SRC.index('elif page == "Stock Analysis":')]
        self.assertNotIn("use_container_width=True,\n                       on_click=_open_stock, args=(\"RELIANCE\"",
                         home)

    def test_search_enter_chips_open_stock(self):
        self.assertIn('stock_search("home_search", navigate=True, '
                      'chip_limit=5)', SRC)
        self.assertIn(".st-key-home_search_query input{height:56px", SRC)
        self.assertIn('content:"Enter', SRC)
        self.assertIn("min-height:32px", SRC)  # small chips
        self.assertIn("on_click=_open_stock", SRC)
        self.assertIn("then press", SRC)  # Enter hint kept
        self.assertNotIn("declare_component", SRC)  # no live type-ahead

    def test_grouped_sidebar_theme_at_bottom_logo(self):
        self.assertIn("ss-logo-bars", SRC)
        self.assertIn('content:"Analyse"', SRC)
        self.assertIn('content:"My stuff"', SRC)
        self.assertIn('content:"Learn"', SRC)
        # PAGES order matches the three groups (4 / 3 / 3 with Day 5 Legal)
        self.assertIn('PAGES = ["Market Home", "Stock Analysis", '
                      '"Compare", "Screener",', SRC)
        self.assertIn('"Watchlists", "Alerts", "Portfolio", '
                      '"Events & IPO", "Methodology",', SRC)
        self.assertIn('"Legal"]', SRC)
        sidebar = SRC[SRC.index("with st.sidebar:"):]
        self.assertLess(sidebar.index('st.radio("Go to"'),
                        sidebar.index('st.markdown("### Theme")'))
        self.assertLess(sidebar.index('st.expander("News & account"'),
                        sidebar.index('st.markdown("### Theme")'))
        # sidebar-only phone nav + auto-close preserved
        self.assertIn("stocksense-autoclose", SRC)

    def test_sparkline_from_real_closes(self):
        ns = _helpers()
        svg = ns["sparkline_svg"]([100, 110, 105, 120])
        self.assertIn("<polyline", svg)
        self.assertIn("var(--mint)", svg)  # one mint end dot
        self.assertIn("4 loaded bars", svg)
        self.assertEqual(ns["sparkline_svg"]([]), "")
        self.assertEqual(ns["sparkline_svg"]([100]), "")

    def test_existing_sections_stay_below_with_labels(self):
        home = SRC[SRC.index('if page == "Market Home":'):
                   SRC.index('elif page == "Stock Analysis":')]
        for text in ("Top gainers", "Top losers", "Most in the news",
                     "News tone leaders", "Sectors", "delay_label",
                     "analysis.market_home"):
            self.assertIn(text, home)
        # sample card comes before the market sections
        self.assertLess(home.index("homepage_sample"),
                        home.index("Top gainers"))
        # no Day 5 legal pages snuck in
        self.assertNotIn('"Disclaimer"', SRC)
        self.assertNotIn('"Privacy"', SRC)


if __name__ == "__main__":
    unittest.main()
