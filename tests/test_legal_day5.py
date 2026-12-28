"""Day 5: hide public Log in/Register, Legal page under Learn."""
import unittest
from pathlib import Path

from stocksense import legal

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "app.py").read_text(encoding="utf-8")


class TestLegalDay5(unittest.TestCase):
    def test_accounts_hidden_publicly(self):
        self.assertIn("ACCOUNTS_ENABLED = ADMIN_ENABLED", SRC)
        gate = SRC.index("if not ACCOUNTS_ENABLED:")
        login = SRC.index('c1.button("Log in"')
        self.assertLess(gate, login)  # gate returns before login UI
        self.assertIn('st.expander("News & account" if ACCOUNTS_ENABLED '
                      'else "News")', SRC)

    def test_legal_page_after_methodology_in_learn(self):
        self.assertIn('"Events & IPO", "Methodology",', SRC)
        self.assertIn('"Legal"]', SRC)
        self.assertIn('elif page == "Legal":', SRC)
        self.assertIn("legal.legal_sections()", SRC)
        # grouped headings unchanged (Learn starts at 8th item)
        self.assertIn('content:"Learn"', SRC)
        self.assertIn("stocksense-autoclose", SRC)  # phone auto-close kept

    def test_legal_text_honest_no_signup(self):
        heads = [h for h, _ in legal.legal_sections()]
        self.assertEqual(heads, ["Disclaimer", "Terms of use", "Privacy"])
        all_text = " ".join(
            "\n".join(b for _, b in legal.legal_sections()).split())
        for phrase in ("Nothing on StockSense is investment advice",
                       "promise of profit",
                       "demo prices", "delayed", "without any guarantee",
                       "no sign-up", "does not sell your data",
                       "shared guest space", "not private"):
            self.assertIn(phrase, all_text)
        # Option A: no account/password promise to public visitors
        self.assertNotIn("hashed password", all_text)
        self.assertNotIn("keep your password private", all_text)
        self.assertTrue(legal.LAST_UPDATED)


if __name__ == "__main__":
    unittest.main()
