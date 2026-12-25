"""Day 2 chart fixes: axis, volume, legend/title, tabs overflow."""
import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1].joinpath("app.py").read_text()


def _helpers():
    start = SRC.index("def price_axis_range")
    end = SRC.index("\ndef price_chart")
    ns = {}
    exec(SRC[start:end], ns)
    return ns


class PriceAxis(unittest.TestCase):
    def test_range_padded_around_data_not_zero(self):
        h = _helpers()
        candles = [{"low": 2900, "high": 3000, "close": 2950},
                   {"low": 2850, "high": 2920, "close": 2900}]
        lo, hi = h["price_axis_range"](candles)
        self.assertGreater(lo, 2000)
        self.assertLess(lo, 2850)
        self.assertGreater(hi, 3000)

    def test_no_tozeroy_fill_forcing_zero(self):
        self.assertNotIn("tozeroy", SRC)

    def test_tickformat_readable(self):
        h = _helpers()
        self.assertEqual(h["price_tickformat"]([{"close": 2950}]), ",.0f")
        self.assertEqual(h["price_tickformat"]([{"close": 42.5}]), ",.2f")


class ChartLayout(unittest.TestCase):
    def test_legend_left_below_title_no_overlap(self):
        self.assertIn('legend=dict(orientation="h", y=1.07, x=0', SRC)
        self.assertIn("t=96", SRC)

    def test_volume_visible_range_and_opacity(self):
        self.assertIn("vmax*1.15", SRC)
        self.assertIn("rgba(127,216,190,.68)", SRC)
        self.assertIn("rgba(11,110,84,.62)", SRC)

    def test_tabs_scroll_not_cut(self):
        self.assertIn("overflow-x:auto", SRC)
        self.assertIn("flex:0 0 auto;white-space:nowrap", SRC)
        self.assertIn('"Peers"', SRC)


if __name__ == "__main__":
    unittest.main()
