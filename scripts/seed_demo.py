#!/usr/bin/env python3
"""One-command offline demo seed: demo news + labelled demo events/IPO.
Usage: python scripts/seed_demo.py   (safe to re-run; dedupe applies)"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocksense import features, news_pipeline
from stocksense.nse_universe import default_universe

if __name__ == "__main__":
    report = news_pipeline.run_ingestion(
        news_pipeline.FixtureFetcher(news_pipeline.DEMO_ARTICLES), default_universe())
    print("demo ingestion:", report)
    print("demo events/ipo:", features.seed_demo_events_ipos())
    print("All seeded rows are labelled demo. Run: streamlit run app.py")
