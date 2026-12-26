"""Day 3 (2026-12-26) mobile QA + PDF fixes."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "app.py").read_text()


def _helpers():
    start = SRC.index("def stock_count_label")
    end = SRC.index("def badge_html")
    ns = {"pretty_key": lambda k: str(k).replace("_", " ").title()}
    exec(SRC[start:end], ns)
    return ns


class MobileDay3(unittest.TestCase):
    def test_grammar_one_stock(self):
        ns = _helpers()
        self.assertEqual(ns["stock_count_label"](1), "1 stock")
        self.assertEqual(ns["stock_count_label"](0), "0 stocks")
        self.assertEqual(ns["stock_count_label"](2657), "2,657 stocks")
        self.assertNotIn('({wl["items"]} stocks)', SRC)
        self.assertIn("stock_count_label(wl[\"items\"])", SRC)

    def test_pretty_dates_no_raw_iso(self):
        ns = _helpers()
        self.assertEqual(ns["pretty_date"]("2026-12-25T21:30:00"),
                         "25 Dec 2026, 9:30 pm")
        self.assertEqual(ns["pretty_date"]("2026-12-25"), "25 Dec 2026")
        self.assertEqual(ns["pretty_date"](None), "—")
        self.assertNotIn("[:16].replace", SRC)  # raw ISO truncation gone
        self.assertEqual(ns["_cell_text"]("2026-12-25T09:05:00"),
                         "25 Dec 2026, 9:05 am")
        self.assertNotIn("{", ns["_cell_text"]({"rsi_14": 57.9}))

    def test_sidebar_toggle_clears_headings_and_chevron_visible(self):
        # mobile content starts below the fixed 48px toggle
        self.assertIn("padding:4.4rem 1rem 3rem!important", SRC)
        # chevron svg forced mint in both themes (was near-white in Light)
        self.assertIn('[data-testid="stExpandSidebarButton"] svg', SRC)
        self.assertIn("fill:var(--mint)!important", SRC)
        # sidebar-only nav + auto-close preserved
        self.assertIn("stocksense-autoclose", SRC)

    def test_no_empty_theme_pill(self):
        self.assertIn('.st-key-ss_theme [data-testid="stWidgetLabel"]', SRC)
        self.assertIn("display:none!important", SRC)
        theme_block = SRC[SRC.index('st.radio("Theme"'):]
        self.assertNotIn("help=", theme_block[:220])

    def test_tables_scroll_not_cut(self):
        self.assertIn(".ss-table-wrap{overflow-x:auto", SRC)
        self.assertIn("Swipe the table sideways", SRC)
        self.assertIn('class="ss-table-wrap"', SRC)

    def test_header_no_dangling_dash_and_search_placeholder_short(self):
        self.assertIn('class="ss-stocksym"', SRC)
        self.assertNotIn('— {escape_html(sec.symbol)}', SRC)
        self.assertIn('placeholder="Search SBI, HDFC Bank, zomato\\u2026"',
                      SRC)
        self.assertIn("type, then press", SRC)  # visible Enter hint

    def test_screener_skeleton_before_rows(self):
        block = SRC[SRC.index('elif page == "Screener":'):]
        self.assertLess(block.index('show_skeleton("search")'),
                        block.index("features.screener_rows"))
        self.assertIn("_skel.empty()", block[:600])

    def test_pdf_plain_no_raw_inputs_no_question_marks(self):
        from stocksense import features
        pdf = features.pdf_stock_snapshot("RELIANCE")
        self.assertTrue(pdf.startswith(b"%PDF"))
        lines = [l.replace("\\(", "(").replace("\\)", ")")
                 for l in re.findall(r"\((.*)\) Tj", pdf.decode("latin-1"))]
        joined = "\n".join(lines)
        self.assertNotIn("inputs=", joined)
        self.assertNotIn("{", joined)
        self.assertNotIn("?", joined)  # em dash / rupee no longer "?"
        self.assertIn("Rs. ", joined)
        self.assertIn("Scores (0-100", joined)
        # word-wrapped inside the page: no line near the right edge
        self.assertLessEqual(max(len(l) for l in lines), 82)

    def test_pdf_text_replacements(self):
        from stocksense.features import _pdf_text, _pdf_wrap
        self.assertEqual(_pdf_text("A — B ₹100 ✓"), "A - B Rs. 100 Yes")
        wrapped = _pdf_wrap(["word " * 40])
        self.assertTrue(all(len(l) <= 82 for l in wrapped))
        self.assertTrue(all(not l.endswith("wor") for l in wrapped))


if __name__ == "__main__":
    unittest.main()
