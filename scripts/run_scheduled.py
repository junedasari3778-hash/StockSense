#!/usr/bin/env python3
"""Cron-friendly runner (no daemon): ingest RSS news + evaluate alerts.
Example crontab (weekdays, market hours, IST machine):
  */30 9-15 * * 1-5 cd /path/stocksense-rebuild && python scripts/run_scheduled.py
Failed ingestion keeps last-known-good data. Alerts are in-app only."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stocksense import features, news_pipeline
from stocksense.nse_universe import default_universe

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="offline demo fixtures instead of RSS")
    ap.add_argument("--skip-ingest", action="store_true")
    args = ap.parse_args()
    out = {}
    if not args.skip_ingest:
        fetcher = (news_pipeline.FixtureFetcher(news_pipeline.DEMO_ARTICLES)
                   if args.demo else news_pipeline.RSSFetcher())
        out["ingestion"] = news_pipeline.run_ingestion(fetcher, default_universe())
    out["triggered_alerts"] = features.evaluate_alerts()
    print(json.dumps(out, indent=2, default=str))
