"""Clean config. No premium code, no paywall: core analysis is free.

RSS feeds are public publisher feeds. StockSense stores headline, source,
time and link for evidence/attribution and links out to the publisher; it
does not republish article bodies.
"""
RSS_FEED_SOURCES = [
    {"name": "Economic Times Markets",
     "url": "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms"},
    {"name": "Moneycontrol Market Reports",
     "url": "https://www.moneycontrol.com/rss/marketreports.xml"},
    {"name": "Mint Markets",
     "url": "https://www.livemint.com/rss/markets"},
]
RSS_FEEDS = [f["url"] for f in RSS_FEED_SOURCES]
NEWS_WINDOW_DAYS = 15
SPIKE_THRESHOLD = 3
DISCLAIMER = ("StockSense is an analysis tool, not a trading platform and not "
              "investment advice. Data may be delayed. Verify before deciding.")
