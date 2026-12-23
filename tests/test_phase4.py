import csv, sys, tempfile, unittest
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocksense import analysis, auth, db, features, providers
from stocksense.market_calendar import holiday_on, load_holidays
from stocksense.methodology import METHODOLOGY, methodology_text
from stocksense.nse_universe import load_universe
from stocksense.stock_data import IST, is_market_open

U = load_universe()


class Phase4(unittest.TestCase):
    def setUp(self):
        self.db = tempfile.mktemp(suffix=".db")
        db.init_db(self.db)

    def test_full_universe_and_enrichment(self):
        self.assertGreater(len(U), 2000)
        rel = U.get("RELIANCE")
        self.assertTrue(rel.sector and "NIFTY 50" in rel.indices)
        self.assertGreater(sum(1 for s in U.securities if s.sector), 400)

    def test_auth_and_isolation(self):
        a = auth.register("alice", "password123", self.db)
        b = auth.register("bob", "password456", self.db)
        self.assertEqual(auth.authenticate("alice", "password123", self.db)["id"], a["id"])
        self.assertIsNone(auth.authenticate("alice", "wrong-password", self.db))
        with self.assertRaises(ValueError):
            auth.register("alice", "password123", self.db)
        wl_a = features.create_watchlist("Mine", self.db, user_id=a["id"])
        wl_b = features.create_watchlist("Mine", self.db, user_id=b["id"])
        self.assertNotEqual(wl_a["id"], wl_b["id"])  # same name, different users
        features.watchlist_add(wl_a["id"], "RELIANCE", path=self.db, user_id=a["id"])
        with self.assertRaises(PermissionError):
            features.watchlist_items(wl_a["id"], U, self.db, user_id=b["id"])
        features.portfolio_add("TCS", 1, 100, path=self.db, user_id=a["id"])
        self.assertEqual(len(features.portfolio_analysis(U, self.db, user_id=b["id"])["holdings"]), 0)
        features.create_alert("TCS", "price_above", 1, self.db, user_id=a["id"])
        self.assertEqual(len(features.list_alerts(self.db, user_id=b["id"])), 0)
        features.save_screen("S", {}, [], self.db, user_id=a["id"])
        self.assertEqual(len(features.list_saved_screens(self.db, user_id=b["id"])), 0)

    def test_fundamentals_import_and_honesty(self):
        self.assertFalse(providers.get_fundamentals("RELIANCE", self.db)["available"])
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as fh:
            fh.write("symbol,as_of_date,pe,roe_pct,source\nRELIANCE,2026-12-22,25.5,10.1,test-import\n")
            name = fh.name
        self.assertEqual(providers.import_fundamentals_csv(name, self.db)["imported"], 1)
        got = providers.get_fundamentals("RELIANCE", self.db)
        self.assertTrue(got["available"] and got["fields"]["pe"] == 25.5)
        self.assertIn("2026-12-22", got["note"])

    def test_events_ipos_import(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as fh:
            fh.write("symbol,event_type,title,event_date,source\nTCS,results,TCS results,2027-01-10,test\n")
            name = fh.name
        self.assertEqual(providers.import_events_csv(name, self.db)["imported"], 1)
        self.assertEqual(features.list_events(self.db)[0]["is_demo"], 0)

    def test_compare_normalised(self):
        result = analysis.compare_normalised(["RELIANCE", "TCS", "NOPE"], U, self.db)
        self.assertEqual(result["rebased_series"]["RELIANCE"][0], 100.0)
        self.assertFalse(result["rows"][2]["available"])
        self.assertIn("rebased to 100", result["note"])

    def test_validation_refuses_without_history(self):
        v = analysis.sentiment_vs_price("RELIANCE", self.db)
        self.assertFalse(v["available"])
        self.assertIn("No claim made", v["reason"])

    def test_admin_status_and_methodology(self):
        status = analysis.admin_status(U, self.db)
        self.assertGreater(status["universe_size"], 2000)
        self.assertIn("counts", status)
        self.assertIn("limitations", METHODOLOGY)
        self.assertIn("not investment advice", methodology_text().lower()
                      .replace("no buy/sell/hold advice", "not investment advice"))

    def test_holiday_calendar(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as fh:
            fh.write("date,name\n2026-12-25,Christmas\n")
            name = fh.name
        self.assertEqual(load_holidays(name)["2026-12-25"], "Christmas")
        self.assertEqual(holiday_on(datetime(2026, 12, 25).date(), name), "Christmas")
        # Weekend still closed regardless of holiday file.
        self.assertFalse(is_market_open(datetime(2026, 12, 26, 10, 0, tzinfo=IST)))


if __name__ == "__main__":
    unittest.main()
