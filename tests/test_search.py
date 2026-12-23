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

if __name__ == "__main__":
    unittest.main()
