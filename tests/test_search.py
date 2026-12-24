import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocksense.nse_universe import load_universe

U = load_universe()

class AdvancedSearch(unittest.TestCase):
    def top(self, q): return U.search(q, 8)[0].symbol
    def test_exact_symbol_first(self):
        self.assertEqual(self.top("RELIANCE"), "RELIANCE")
        self.assertEqual(self.top("tcs"), "TCS")
    def test_common_aliases(self):
        self.assertEqual(self.top("sbi"), "SBIN")
        self.assertEqual(self.top("hdfc bank"), "HDFCBANK")
        self.assertEqual(self.top("infosys"), "INFY")
        self.assertEqual(self.top("airtel"), "BHARTIARTL")
    def test_partial_words(self):
        self.assertIn("TMPV", [s.symbol for s in U.search("tata mot", 8)])
        self.assertEqual(self.top("hdfc"), "HDFCBANK")
    def test_typo_tolerant(self):
        self.assertEqual(self.top("relince"), "RELIANCE")
    def test_popular_when_empty(self):
        self.assertEqual([s.symbol for s in U.search("", 3)],
                         ["RELIANCE", "TCS", "HDFCBANK"])
    def test_no_match_empty(self):
        self.assertEqual(U.search("xyzqqzz", 8), [])
    def test_all_universe_searchable(self):
        self.assertGreater(len(U), 2600)
        for sym in ("RELIANCE", "SBIN", "TMPV"):
            self.assertEqual(self.top(sym), sym)

class Day1AliasExpansion(unittest.TestCase):
    """Day 1 of the 42-day plan (2026-12-24): common-name aliases."""
    def top(self, q): return U.search(q, 8)[0].symbol
    def syms(self, q): return [s.symbol for s in U.search(q, 8)]

    def test_bank_short_names(self):
        cases = {"sbi": "SBIN", "state bank": "SBIN", "hdfc": "HDFCBANK",
                 "hdfc ltd": "HDFCBANK", "hdfc life": "HDFCLIFE",
                 "hdfc amc": "HDFCAMC", "icici": "ICICIBANK",
                 "icici lombard": "ICICIGI", "kotak": "KOTAKBANK",
                 "axis": "AXISBANK", "bob": "BANKBARODA", "pnb": "PNB",
                 "canara": "CANBK", "union bank": "UNIONBANK",
                 "bank of india": "BANKINDIA", "indusind": "INDUSINDBK",
                 "federal bank": "FEDERALBNK", "idfc": "IDFCFIRSTB",
                 "yes bank": "YESBANK", "au bank": "AUBANK",
                 "sbi life": "SBILIFE", "sbi card": "SBICARD",
                 "lic": "LICI", "lic housing": "LICHSGFIN"}
        for q, sym in cases.items():
            self.assertEqual(self.top(q), sym, q)

    def test_group_queries_rank_best_known_first(self):
        # Ambiguous group words are not pinned to one company, but the
        # best-known group company must come first.
        self.assertEqual(self.top("bajaj"), "BAJFINANCE")
        self.assertEqual(self.top("adani"), "ADANIENT")
        self.assertEqual(self.top("tata"), "TCS")
        self.assertEqual(self.top("mahindra"), "M&M")
        self.assertIn("TATASTEEL", self.syms("tata"))
        self.assertIn("BAJAJ-AUTO", self.syms("bajaj"))

    def test_tata_and_adani_companies(self):
        cases = {"tata motors": "TMPV", "tata steel": "TATASTEEL",
                 "tata power": "TATAPOWER", "tata consumer": "TATACONSUM",
                 "tata elxsi": "TATAELXSI", "adani ports": "ADANIPORTS",
                 "adani power": "ADANIPOWER", "adani green": "ADANIGREEN",
                 "bajaj finance": "BAJFINANCE", "bajaj finserv": "BAJAJFINSV",
                 "bajaj auto": "BAJAJ-AUTO", "bajaj housing": "BAJAJHFL"}
        for q, sym in cases.items():
            self.assertEqual(self.top(q), sym, q)
        self.assertIn("TMCV", self.syms("tata motors"))

    def test_it_and_auto_names(self):
        cases = {"infosys": "INFY", "wipro": "WIPRO", "hcl": "HCLTECH",
                 "tech mahindra": "TECHM", "ltimindtree": "LTM",
                 "mindtree": "LTM", "persistent": "PERSISTENT",
                 "maruti": "MARUTI", "suzuki": "MARUTI", "hero": "HEROMOTOCO",
                 "royal enfield": "EICHERMOT", "tvs motor": "TVSMOTOR",
                 "ashok leyland": "ASHOKLEY", "jlr": "TMPV"}
        for q, sym in cases.items():
            self.assertEqual(self.top(q), sym, q)

    def test_brand_and_old_names(self):
        cases = {"zomato": "ETERNAL", "blinkit": "ETERNAL",
                 "swiggy": "SWIGGY", "paytm": "PAYTM", "dmart": "DMART",
                 "zudio": "TRENT", "tanishq": "TITAN", "fevicol": "PIDILITIND",
                 "policybazaar": "POLICYBZR", "dominos india": "JUBLFOOD",
                 "jockey india": "PAGEIND", "colgate": "COLPAL",
                 "bata": "BATAINDIA", "nestle": "NESTLEIND",
                 "hul": "HINDUNILVR", "airtel": "BHARTIARTL",
                 "vodafone": "IDEA", "vi": "IDEA", "indigo": "INDIGO",
                 "nykaa": "NYKAA", "groww": "GROWW"}
        for q, sym in cases.items():
            self.assertEqual(self.top(q), sym, q)

    def test_psu_and_sector_short_names(self):
        cases = {"ril": "RELIANCE", "jio": "JIOFIN", "ntpc": "NTPC",
                 "power grid": "POWERGRID", "pgcil": "POWERGRID",
                 "ongc": "ONGC", "coal india": "COALINDIA",
                 "indian oil": "IOC", "bpcl": "BPCL", "hpcl": "HINDPETRO",
                 "gail": "GAIL", "pfc": "PFC", "irfc": "IRFC",
                 "hal": "HAL", "bel": "BEL", "irctc": "IRCTC",
                 "nalco": "NATIONALUM", "jsw": "JSWSTEEL",
                 "vedanta": "VEDL", "ultratech": "ULTRACEMCO",
                 "ambuja": "AMBUJACEM", "asian paints": "ASIANPAINT",
                 "sun pharma": "SUNPHARMA", "dr reddy": "DRREDDY",
                 "divis": "DIVISLAB", "apollo hospital": "APOLLOHOSP",
                 "max healthcare": "MAXHEALTH", "medanta": "MEDANTA",
                 "dr lal": "LALPATHLAB", "angel broking": "ANGELONE",
                 "bombay stock exchange": "BSE", "mcx": "MCX",
                 "cdsl": "CDSL", "lodha": "LODHA"}
        for q, sym in cases.items():
            self.assertEqual(self.top(q), sym, q)

    def test_exact_symbol_beats_alias_and_prefix(self):
        self.assertEqual(self.top("lt"), "LT")
        self.assertEqual(self.top("nh"), "NH")
        self.assertEqual(self.top("acc"), "ACC")
        # "jio" belongs to Jio Financial now, not Reliance Industries.
        self.assertEqual(self.top("jio"), "JIOFIN")
        self.assertNotIn("RELIANCE", self.syms("jio"))

    def test_hand_alias_symbols_all_exist(self):
        from stocksense.nse_universe import HAND_ALIASES, POPULAR_SYMBOLS
        for sym in list(HAND_ALIASES) + list(POPULAR_SYMBOLS):
            self.assertIsNotNone(U.get(sym), sym)

    def test_no_duplicate_hand_aliases(self):
        from collections import defaultdict
        from stocksense.nse_universe import HAND_ALIASES, normalize_text
        seen = defaultdict(set)
        for sym, aliases in HAND_ALIASES.items():
            for alias in aliases:
                seen[normalize_text(alias)].add(sym)
        dupes = {a: s for a, s in seen.items() if len(s) > 1}
        self.assertEqual(dupes, {})

    def test_headline_matching_not_broken_by_short_aliases(self):
        # Risky short aliases must not match ordinary lower-case words.
        syms = [m.symbol for m in U.match_stocks(
            "the hero of the match said oil prices may rise")]
        self.assertNotIn("HEROMOTOCO", syms)
        self.assertNotIn("OIL", syms)
        # But acronym form and clear names still match.
        syms = [m.symbol for m in U.match_stocks(
            "SBI and HDFC Bank rose; Zomato parent Eternal gained")]
        self.assertIn("SBIN", syms)
        self.assertIn("HDFCBANK", syms)
        self.assertIn("ETERNAL", syms)

if __name__ == "__main__":
    unittest.main()

class SearchCrashRegressions(unittest.TestCase):
    """Live crashes 2026-12-23: stale cached Universe lacked popular();
    ss_page mutated after sidebar radio instantiation."""
    def test_app_has_no_direct_popular_or_search_calls(self):
        src = open("app.py").read()
        self.assertNotIn("universe.popular(", src)
        self.assertNotIn("universe.search(", src)
        self.assertIn("_popular_stocks(6)", src)
        self.assertIn("on_click=_open_stock", src)
    def test_ss_page_only_in_callback_or_pre_widget(self):
        src = open("app.py").read()
        # exactly 3 assignments, all pre-radio or in a button callback:
        # pending live-search navigation, pre-radio guard, _open_stock
        self.assertEqual(src.count('st.session_state["ss_page"] ='), 3)


class ClassicEnterSearchWiring(unittest.TestCase):
    """Live type-ahead parked 2026-12-24 (Juned): stable Enter search."""
    def test_classic_enter_search_no_live_dropdown(self):
        src = open("app.py").read()
        self.assertIn("st.text_input(", src)
        self.assertIn("then press Enter", src)
        self.assertIn("_search_stocks(query.strip()", src)
        self.assertNotIn("_live_search_options", src)
        self.assertNotIn("_live_pick", src)
        self.assertNotIn("declare_component", src)

