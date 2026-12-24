import json, shutil, subprocess, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocksense.live_search import COMPONENT_DIR, live_search_payload
from stocksense.nse_universe import load_universe

U = load_universe()
ROWS = live_search_payload(U)
HTML = (COMPONENT_DIR / "index.html").read_text(encoding="utf-8")


class LiveSearchPayload(unittest.TestCase):
    def test_covers_whole_universe_compactly(self):
        self.assertEqual(len(ROWS), len(U))
        self.assertGreater(len(ROWS), 2600)
        for row in ROWS:
            self.assertEqual(len(row), 6)
        # Compact enough to send to the browser in one component arg.
        self.assertLess(len(json.dumps(ROWS)), 400_000)

    def test_jio_alias_present_for_live_typing(self):
        jiofin = [r for r in ROWS if r[0] == "JIOFIN"][0]
        self.assertIn("jio", jiofin[3].split("|"))
        self.assertEqual(jiofin[2], U.get("JIOFIN").sector or "Unclassified")


class LiveSearchComponent(unittest.TestCase):
    def test_suggestions_on_every_keystroke_no_enter(self):
        self.assertIn('input.addEventListener("input", render)', HTML)
        self.assertIn("searchStocks(stocks, q, 8)", HTML)

    def test_tap_opens_stock_via_component_value(self):
        self.assertIn("streamlit:setComponentValue", HTML)
        self.assertIn("streamlit:componentReady", HTML)
        self.assertIn("streamlit:setFrameHeight", HTML)
        self.assertIn("nonce: Date.now()", HTML)

    def test_keyboard_and_phone_friendly(self):
        for token in ("ArrowDown", "ArrowUp", "Escape",
                      'enterkeyhint="search"', "font-size: 16px",
                      'role="combobox"', 'role="listbox"'):
            self.assertIn(token, HTML)

    def test_no_external_resources(self):
        self.assertNotIn("http://", HTML)
        self.assertNotIn("https://", HTML)
        self.assertNotIn("<script src", HTML)

    def test_theme_variables_drive_colours(self):
        for var in ("--panel", "--ink", "--mint", "--line"):
            self.assertIn(f"var({var}", HTML)


class LiveSearchRankingInBrowser(unittest.TestCase):
    """Run the component's own JS ranking under node (if present) and
    check j -> ji -> jio narrows exactly like the Python search."""

    def run_js(self, queries):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not available")
        logic = HTML.split("// SEARCH-LOGIC-START", 1)[1] \
                    .split("\n", 1)[1] \
                    .split("// SEARCH-LOGIC-END")[0]
        script = logic + f"""
const stocks = prepareStocks({json.dumps(ROWS)});
const out = {{}};
for (const q of {json.dumps(queries)})
  out[q] = searchStocks(stocks, q, 8).map(s => s.symbol);
console.log(JSON.stringify(out));
"""
        proc = subprocess.run([node], input=script, capture_output=True,
                              text=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_j_ji_jio_narrows_live(self):
        out = self.run_js(["j", "ji", "jio"])
        self.assertEqual(out["j"][0], "JIOFIN")
        self.assertEqual(out["ji"][0], "JIOFIN")
        self.assertEqual(out["jio"][0], "JIOFIN")
        self.assertLess(len(out["jio"]), len(out["j"]))

    def test_js_ranking_matches_python(self):
        queries = ["j", "ji", "jio", "sbi", "hdfc", "tata", "bajaj",
                   "zomato", "tata mot", "airtel", "bob"]
        out = self.run_js(queries + ["relince"])
        for q in queries:
            self.assertEqual(out[q],
                             [s.symbol for s in U.search(q, 8)], q)
        # Typo path uses edit distance in JS vs difflib in Python:
        # tail order may differ, the best match must not.
        self.assertEqual(out["relince"][0], "RELIANCE")


class LiveSearchAppWiring(unittest.TestCase):
    def test_app_uses_native_live_dropdown_no_iframe(self):
        # Regression (2026-12-24): custom component iframe left Juned
        # typing on his phone with nothing coming. Native selectbox
        # filters on every keystroke and cannot fail to load.
        src = Path("app.py").read_text(encoding="utf-8")
        self.assertIn("_live_search_options", src)
        self.assertIn("index=None", src)
        self.assertIn("on_change=_live_pick", src)
        self.assertNotIn("declare_component", src)
        self.assertNotIn("Classic search (press Enter)", src)
        # Alias keywords in labels so type-to-filter finds zomato/sbi.
        self.assertIn("HAND_ALIASES", src)
        self.assertIn("also: ", src)


if __name__ == "__main__":
    unittest.main()
