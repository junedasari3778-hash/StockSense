"""
news_fetcher.py — Fetches news from RSS feeds + Reddit India finance communities
"""
import re, feedparser
from datetime import datetime, timedelta
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from config import RSS_FEEDS, STOCK_KEYWORDS, NEWS_WINDOW_DAYS, SPIKE_THRESHOLD
import db

analyzer = SentimentIntensityAnalyzer()

# Reddit India finance RSS feeds (no API key needed)
REDDIT_FEEDS = [
    "https://www.reddit.com/r/IndiaInvestments/.rss",
    "https://www.reddit.com/r/IndianStockMarket/.rss",
    "https://www.reddit.com/r/NSEIndia/.rss",
]

def clean_text(text):
    text = re.sub(r"http\S+", "", text)
    text = re.sub(r"[^a-zA-Z\s]", "", text)
    return text.lower().strip()

def match_stock(headline):
    hl = headline.lower()
    return [t for t, kws in STOCK_KEYWORDS.items() if any(k in hl for k in kws)]

def get_sentiment(text):
    compound  = analyzer.polarity_scores(text)["compound"]
    score_100 = int((compound + 1) / 2 * 100)
    label = "Positive" if compound >= 0.05 else "Negative" if compound <= -0.05 else "Neutral"
    return label, score_100

def get_conclusion(pos, neg):
    if pos > neg: return "Profitable"
    if neg > pos: return "Not Profitable"
    return "Neutral"

def is_spike(pos, neg):
    return neg >= 5 and neg >= (pos + SPIKE_THRESHOLD)

def summarize_with_ai(headlines, api_key):
    if not api_key or not headlines:
        return ""
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=api_key)
        bullets = "\n".join(f"- {h}" for h in headlines[:10])
        msg = client.messages.create(
            model="claude-haiku-4-5-20251001", max_tokens=150,
            messages=[{"role":"user","content":
                f"Summarize these Indian stock market headlines in 2 sentences:\n{bullets}"}])
        return msg.content[0].text.strip()
    except:
        return ""

def fetch_feed(url, days=NEWS_WINDOW_DAYS):
    feed   = feedparser.parse(url)
    cutoff = datetime.now() - timedelta(days=days)
    out    = []
    for e in feed.entries:
        try:
            pub = datetime(*e.published_parsed[:6]) if getattr(e,"published_parsed",None) else datetime.now()
            if pub >= cutoff:
                title = getattr(e, "title", "") or ""
                if title:
                    out.append({"title": title, "date": pub, "link": getattr(e,"link","")})
        except:
            continue
    return out

def fetch_all_news():
    articles = []
    for url in RSS_FEEDS + REDDIT_FEEDS:
        try:
            articles.extend(fetch_feed(url))
        except Exception as e:
            print(f"Skipped {url}: {e}")
    return articles

def run_pipeline(api_key=""):
    db.init_db()
    db.clear_news_table()
    articles = fetch_all_news()

    counts   = {t: {"Positive":0,"Negative":0,"Neutral":0,"scores":[]} for t in STOCK_KEYWORDS}
    by_stock = {t: [] for t in STOCK_KEYWORDS}
    saved    = 0

    for art in articles:
        raw     = art["title"]
        cleaned = clean_text(raw)
        matched = match_stock(raw)
        if not matched:
            continue
        label, score100 = get_sentiment(cleaned)
        for ticker in matched:
            db.insert_news(ticker, raw, label, score100, art["date"], art["link"])
            counts[ticker][label]          += 1
            counts[ticker]["scores"].append(score100)
            by_stock[ticker].append(raw)
            saved += 1

    for ticker, c in counts.items():
        pos, neg, neu = c["Positive"], c["Negative"], c["Neutral"]
        scores    = c["scores"]
        avg_score = int(sum(scores)/len(scores)) if scores else 50
        conclusion= get_conclusion(pos, neg)
        alert     = 1 if is_spike(pos, neg) else 0
        db.upsert_summary(ticker, pos, neg, neu, avg_score, conclusion, alert)

    return saved

if __name__ == "__main__":
    print(f"Done. {run_pipeline()} articles saved.")