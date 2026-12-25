import ast
import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1].joinpath("app.py").read_text()


def _load():
    """Exec only the pure theme definitions/helpers from app.py."""
    start = SRC.index("THEMES = {")
    end = SRC.index('st.session_state.setdefault("ss_theme"')
    ns = {}
    exec(SRC[start:end], ns)
    return ns


def _lum(hex_colour):
    h = hex_colour.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    rgb = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
           for c in rgb]
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def _contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class Theme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ns = _load()

    def test_both_themes_same_variables(self):
        themes = self.ns["THEMES"]
        self.assertEqual(set(themes), {"Dark", "Light"})
        self.assertEqual(set(themes["Dark"]), set(themes["Light"]))
        self.assertEqual(set(self.ns["CHART_THEMES"]["Dark"]),
                         set(self.ns["CHART_THEMES"]["Light"]))

    def test_dark_is_default_and_bad_values_fall_back(self):
        self.assertIn('setdefault("ss_theme", "Dark")', SRC)
        self.assertEqual(self.ns["theme_name"](None), "Dark")
        self.assertEqual(self.ns["theme_name"]("neon"), "Dark")
        self.assertEqual(self.ns["theme_name"]("Light"), "Light")

    def test_sidebar_toggle_persists_in_session(self):
        self.assertIn('st.radio("Theme", ["Dark", "Light"], key="ss_theme"',
                      SRC)
        self.assertIn("horizontal=True", SRC)
        # toggle lives inside the sidebar block, under the brand
        self.assertLess(SRC.index("with st.sidebar:"),
                        SRC.index('st.radio("Theme"'))

    def test_css_built_from_variables_no_hardcoded_surfaces(self):
        css = self.ns["theme_css"]("Light", ":root{__THEME_VARS__}")
        self.assertIn("--bg:#F6F7F5", css)
        self.assertIn("--ink:#14201B", css)
        body = SRC[SRC.index('CSS_TEMPLATE = """'):SRC.index('CSS = theme_css')]
        # no hex colours in the shared template: variables only
        self.assertEqual(re.findall(r"#[0-9A-Fa-f]{6}", body), [])
        for var in ("var(--sidebar)", "var(--hover)", "var(--selected)",
                    "var(--skel1)", "var(--skel2)", "var(--up-bg)",
                    "var(--down-bg)", "var(--shadow)"):
            self.assertIn(var, body)

    def test_readable_contrast_both_themes(self):
        for name, t in self.ns["THEMES"].items():
            for bg in ("--bg", "--panel", "--panel2", "--sidebar"):
                self.assertGreaterEqual(
                    _contrast(t["--ink"], t[bg]), 7.0, f"{name} ink/{bg}")
                self.assertGreaterEqual(
                    _contrast(t["--muted"], t[bg]), 4.5, f"{name} muted/{bg}")
                self.assertGreaterEqual(
                    _contrast(t["--mint"], t[bg]), 3.0, f"{name} mint/{bg}")
                self.assertGreaterEqual(
                    _contrast(t["--red"], t[bg]), 3.0, f"{name} red/{bg}")

    def test_charts_and_tables_follow_theme(self):
        self.assertIn('CHART = CHART_THEMES[CURRENT_THEME]', SRC)
        self.assertIn('gridcolor=CHART["grid"]', SRC)
        self.assertNotIn('color="#7FD8BE"', SRC.split("CHART_THEMES")[1]
                         .split("def theme_name")[1])
        self.assertIn("THEMES[CURRENT_THEME]", SRC)  # dataframe styler

    def test_native_popovers_and_skeleton_themed(self):
        for marker in ('[data-baseweb="popover"]', '[role="option"]',
                       "input::placeholder", ".st-key-ss_theme",
                       "color-scheme:var(--scheme)"):
            self.assertIn(marker, SRC)

    def test_preserved_behaviour_markers(self):
        self.assertIn("on_click=_open_stock", SRC)
        self.assertIn("stocksense-autoclose", SRC)
        self.assertIn("show_skeleton", SRC)
        self.assertIn("ADMIN_ENABLED", SRC)
        self.assertIn("badge_html(chart)", SRC)


if __name__ == "__main__":
    unittest.main()


class ChartThemeFixes(unittest.TestCase):
    def test_plotly_theme_none_and_explicit_axis_fonts(self):
        # Streamlit default plotly theme repainted axis text white in Light
        self.assertGreaterEqual(SRC.count("theme=None"), 3)
        self.assertIn('tickfont=dict(color=CHART["muted"]', SRC)
        self.assertIn('titlefont=dict(color=CHART["muted"]', SRC)
        self.assertIn('font=dict(color=CHART["muted"], size=11)', SRC)  # legend
        self.assertIn('_axis("Price (₹)"', SRC)
        self.assertIn('_axis("Date", nticks=6', SRC)
        self.assertIn('_axis("Volume"', SRC)

    def test_theme_label_visible(self):
        # Heading carries the label; the radio widget label rendered as
        # an empty invisible pill in the sidebar, so it is collapsed.
        self.assertIn('st.markdown("### Theme")', SRC)
        block = SRC[SRC.index('st.radio("Theme"'):SRC.index('st.radio("Theme"')+300]
        self.assertIn('label_visibility="collapsed"', block)
        self.assertLess(SRC.index('st.markdown("### Theme")'),
                        SRC.index('st.radio("Theme"'))

    def test_chart_ticks_not_clipped_or_overlapping(self):
        self.assertIn("automargin=True", SRC)
        self.assertIn("margin=dict(l=12, r=84, t=96, b=72)", SRC)
        self.assertIn('tickprefix="₹"', SRC)
        self.assertIn('tickformat=".3s"', SRC)  # ₹2.52k, not ₹2,523.85
        self.assertIn("nticks=6", SRC)
        self.assertIn("tickangle=-30", SRC)
        self.assertIn('tickformat="%d %b"', SRC)
        self.assertIn("vertical_spacing=0.09", SRC)
        self.assertIn("showticklabels=False", SRC)  # dates only under volume
        self.assertIn('xanchor="right"', SRC)  # legend clear of title

    def test_sentiment_history_no_scalar_dict_line_chart(self):
        self.assertNotIn('st.line_chart({h["day"]', SRC)
        self.assertIn("sentiment_history_chart(data[\"news\"][\"history\"])", SRC)
        start = SRC.index("def sentiment_history_points")
        end = SRC.index("def sentiment_history_chart")
        ns = {}
        exec(SRC[start:end], ns)
        pts = ns["sentiment_history_points"]([
            {"day": "2026-12-21", "sentiment_score": "60"},
            {"day": "2026-12-20", "sentiment_score": 55},
            {"day": None, "sentiment_score": 50},
            {"day": "2026-12-22", "sentiment_score": None},
            {"day": "2026-12-23", "sentiment_score": "bad"},
            None,
        ])
        self.assertEqual(pts, [("2026-12-20", 55.0), ("2026-12-21", 60.0)])
        self.assertEqual(ns["sentiment_history_points"](None), [])
