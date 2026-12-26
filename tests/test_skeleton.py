import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1].joinpath("app.py").read_text()


def _skeleton_html(kind):
    """Exec only the pure skeleton_html function from app.py."""
    match = re.search(r"\ndef skeleton_html\(kind\):.*?\n\n\ndef show_skeleton",
                      SRC, re.S)
    assert match, "skeleton_html not found in app.py"
    namespace = {}
    exec(match.group(0).rsplit("\n\n\ndef show_skeleton", 1)[0], namespace)
    return namespace["skeleton_html"](kind)


class SkeletonLoading(unittest.TestCase):
    def test_stock_skeleton_has_header_price_chart_and_3_cards(self):
        html = _skeleton_html("stock")
        for cls in ("eyebrow", "name", "price", "chart"):
            self.assertIn(f'class="b {cls}"', html)
        self.assertEqual(html.count('class="b card"'), 3)

    def test_search_and_indices_skeletons(self):
        self.assertEqual(_skeleton_html("search").count('class="b row"'), 4)
        self.assertEqual(_skeleton_html("indices").count('class="idx"'), 4)

    def test_every_skeleton_has_mint_topbar_and_a11y_label(self):
        for kind in ("stock", "search", "indices"):
            html = _skeleton_html(kind)
            self.assertIn("ss-topbar", html)
            self.assertIn('aria-label="Loading"', html)

    def test_unknown_kind_rejected(self):
        with self.assertRaises(ValueError):
            _skeleton_html("sidebar")

    def test_css_shimmer_topbar_and_reduced_motion(self):
        self.assertIn("@keyframes ss-shimmer", SRC)
        self.assertIn("@keyframes ss-topbar", SRC)
        self.assertIn("prefers-reduced-motion", SRC)
        self.assertIn("height:2px", SRC)  # thin top bar

    def test_placeholders_cleared_and_no_fake_delay(self):
        for kind in ("indices", "stock", "search"):
            self.assertIn(f'show_skeleton("{kind}")', SRC)
        # Day 3 added a Screener skeleton (old-content flash fix)
        self.assertEqual(SRC.count("_skel.empty()"), 4)
        self.assertNotIn("time.sleep", SRC)
        self.assertNotIn("sleep(", SRC)

    def test_no_skeleton_on_small_controls(self):
        # Only large-area kinds; none for buttons/tabs/sidebar/search box.
        kinds = re.findall(r'show_skeleton\("(\w+)"\)', SRC)
        self.assertEqual(sorted(kinds),
                         ["indices", "search", "search", "stock"])

    def test_preserved_behaviour_markers(self):
        self.assertIn("on_click=_open_stock", SRC)          # search nav
        self.assertIn("stocksense-autoclose", SRC)          # mobile sidebar
        self.assertIn("badge_html(chart)", SRC)             # demo label
        self.assertIn("ADMIN_ENABLED", SRC)                 # admin hidden


if __name__ == "__main__":
    unittest.main()
