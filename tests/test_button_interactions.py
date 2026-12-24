"""Day 1 extra button interactions (Juned-approved, 2026-12-24).

a) Saved state only after a real save succeeds.
b) PDF preparing -> ready only after real PDF bytes exist.
c) Primary Analyse (tap-to-open stock) border chase + press feedback,
   subtle mint in Dark and Light, reduced-motion safe.
No Day 2 chart work; search/sidebar/skeleton/theme preserved.
"""
import json
import re
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1].joinpath("app.py").read_text()


def _helpers():
    start = SRC.index("def _action_signature")
    end = SRC.index("\n\ndef badge_html")
    ns = {"json": json}
    exec(SRC[start:end], ns)
    return ns


class SavedStateIsReal(unittest.TestCase):
    def test_signature_changes_with_inputs(self):
        sig = _helpers()["_action_signature"]
        base = sig("save_screen", 0, "Mine", {"rsi_14": {"max": 70}}, ["symbol"])
        self.assertEqual(base, sig("save_screen", 0, "Mine",
                                   {"rsi_14": {"max": 70}}, ["symbol"]))
        self.assertNotEqual(base, sig("save_screen", 0, "Other",
                                      {"rsi_14": {"max": 70}}, ["symbol"]))
        self.assertNotEqual(base, sig("save_screen", 0, "Mine",
                                      {"rsi_14": {"max": 60}}, ["symbol"]))

    def test_saved_label_set_only_after_confirmed_row(self):
        block = SRC[SRC.index("_save_sig ="):SRC.index("saved = features.list_saved_screens")]
        self.assertIn('"\\u2713 Saved" if _is_saved else "Save screen"', block)
        # success state is written only inside the confirmed-row branch
        self.assertLess(block.index("_saved_row.get(\"name\")"),
                        block.index('st.session_state["ss_saved_screen_sig"]'))
        self.assertIn("could not be saved", block)
        self.assertIn("disabled=_is_saved or not name.strip()", block)

    def test_watchlist_saved_read_back_from_database(self):
        block = SRC[SRC.index("_in_watchlist ="):SRC.index('key=f"rm{wl')]
        self.assertIn('item["stock_ticker"] for item in items', block)
        self.assertIn('"\\u2713 Saved" if _in_watchlist', block)
        self.assertIn("disabled=_in_watchlist", block)
        self.assertIn("could not be saved to this", block)


class PdfPreparingThenReady(unittest.TestCase):
    def test_ready_only_for_matching_real_pdf_bytes(self):
        ready = _helpers()["_pdf_ready_for"]
        state = {"symbol": "SBIN", "provider": "demo", "data": b"%PDF-1.4 x"}
        self.assertTrue(ready(state, "SBIN", "demo"))
        self.assertFalse(ready(state, "TCS", "demo"))       # stock changed
        self.assertFalse(ready(state, "SBIN", "yfinance"))  # provider changed
        self.assertFalse(ready({**state, "data": b"nope"}, "SBIN", "demo"))
        self.assertFalse(ready(None, "SBIN", "demo"))
        self.assertFalse(ready({"symbol": "SBIN"}, "SBIN", "demo"))

    def test_preparing_wraps_real_generation_no_fake_delay(self):
        block = SRC[SRC.index("# Honest two-step PDF"):SRC.index("with tabs[1]:")]
        self.assertIn('"Prepare PDF snapshot"', block)
        self.assertIn('st.spinner(f"Preparing PDF snapshot for ', block)
        self.assertLess(block.index("st.spinner"),
                        block.index("features.pdf_stock_snapshot"))
        self.assertIn('"\\u2713 PDF ready \\u2014 Download PDF snapshot"', block)
        self.assertIn('bytes(_pdf_bytes).startswith(b"%PDF")', block)
        self.assertIn("Nothing was", block)  # honest failure, no ready state
        self.assertNotIn("sleep", block)
        # PDF is no longer generated eagerly on every rerun
        self.assertNotIn('st.download_button("Download PDF snapshot",\n'
                         '                           features.pdf_stock_snapshot', SRC)


class PrimaryAnalyseBorderChase(unittest.TestCase):
    def test_border_chase_hover_focus_and_press(self):
        for marker in ("@property --ss-chase-angle",
                       "@keyframes ss-border-chase",
                       "conic-gradient(from var(--ss-chase-angle)",
                       "animation:ss-border-chase 1.7s linear infinite",
                       "transform:scale(.985)"):
            self.assertIn(marker, SRC)
        # applied to tap-to-open stock results + popular/recent chips
        self.assertIn('[class*="_result_"] button:hover', SRC)
        self.assertIn('[class*="_chip_"] button:hover', SRC)
        self.assertIn('[class*="_result_"] button:active', SRC)
        self.assertIn("button:focus-visible", SRC)

    def test_subtle_mint_variables_both_themes_no_hex(self):
        css = SRC[SRC.index("Day 1 extra: quiet button"):SRC.index("[data-testid=\"stCheckbox\"]")]
        self.assertIn("var(--mint)", css)
        self.assertIn("var(--mint-dim)", css)
        self.assertIn("var(--panel)", css)
        self.assertEqual(re.findall(r"#[0-9A-Fa-f]{6}", css), [])

    def test_reduced_motion_and_touch_guards(self):
        css = SRC[SRC.index("Day 1 extra: quiet button"):SRC.index("[data-testid=\"stCheckbox\"]")]
        self.assertIn("@media(hover:none)", css)
        self.assertIn("@media(prefers-reduced-motion:reduce)", css)
        self.assertIn("animation:none", css)
        self.assertIn("transform:none", css)

    def test_preserved_behaviour_markers(self):
        self.assertIn("on_click=_open_stock", SRC)       # classic search
        self.assertIn("press Enter", SRC)
        self.assertIn("stocksense-autoclose", SRC)       # mobile sidebar
        self.assertIn("show_skeleton", SRC)              # skeleton loading
        self.assertIn('setdefault("ss_theme", "Dark")', SRC)
        self.assertIn("badge_html(chart)", SRC)          # honest data label


if __name__ == "__main__":
    unittest.main()
