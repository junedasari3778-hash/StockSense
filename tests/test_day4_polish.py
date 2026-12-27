"""Day 4 phone polish (2026-12-27, Juned screenshots)."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = (ROOT / "app.py").read_text()
POLISH = SRC[SRC.index("Day 4 phone polish"):SRC.index("/* skeleton loading")]


class Day4PhonePolish(unittest.TestCase):
    def test_chips_wrap_as_small_pills_not_full_width(self):
        # Streamlit stacks columns on phones; the chip row must opt out
        self.assertIn('[data-testid="stHorizontalBlock"]:has(', POLISH)
        self.assertIn("flex-direction:row!important", POLISH)
        self.assertIn("flex-wrap:wrap!important", POLISH)
        self.assertIn("flex:0 0 auto!important", POLISH)
        self.assertIn("width:auto!important", POLISH)
        self.assertIn("min-height:32px!important", POLISH)
        self.assertIn("height:32px!important", POLISH)
        # chips still tap-to-open the stock
        self.assertIn("on_click=_open_stock", SRC)

    def test_home_cards_compact_on_phone(self):
        self.assertIn(".ss-home-cards{grid-template-columns:repeat(3,1fr)",
                      POLISH)
        self.assertIn(".ss-home-card{border-radius:14px;"
                      "padding:.65rem .6rem}", POLISH)
        self.assertIn(".ss-home-card .v{font-size:1.02rem", POLISH)
        self.assertIn(".ss-home-card .s{font-size:.68rem", POLISH)

    def test_sidebar_toggle_solid_halo_over_scrolled_text(self):
        self.assertIn('[data-testid="stSidebarCollapsedControl"]', POLISH)
        self.assertIn("box-shadow:0 0 0 6px var(--bg)", POLISH)
        self.assertIn("width:44px!important;height:44px!important", POLISH)
        # sidebar-only phone nav + auto-close preserved
        self.assertIn("stocksense-autoclose", SRC)
        self.assertIn('[data-testid="stSidebar"]{min-width:78vw', SRC)

    def test_search_text_centred_in_56px_box(self):
        self.assertIn('.st-key-home_search_query [data-baseweb="input"]',
                      POLISH)
        self.assertIn("align-items:center!important", POLISH)
        self.assertIn("padding-top:0!important", POLISH)
        self.assertIn(".st-key-home_search_query input::placeholder",
                      POLISH)
        self.assertIn(".st-key-home_search_query input{height:56px", SRC)


if __name__ == "__main__":
    unittest.main()
