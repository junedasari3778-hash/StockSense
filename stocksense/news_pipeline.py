"""Safe news ingestion (Phase 2).

fetch (abstraction) -> match + score -> staging table -> dedupe ->
atomic publish (one transaction) -> summaries + sentiment history.

Safety rules:
- A failed/empty fetch NEVER touches published news (last-known-good kept).
- The same story from several feeds is published once per stock.
- Publish is a single transaction: partial failures roll back.
- No network in tests: inject a fixture fetcher.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from . import db
from .config import NEWS_WINDOW_DAYS, RSS_FEED_SOURCES, RSS_FEEDS, SPIKE_THRESHOLD
from .nse_universe import default_universe, normalize_text
from .security import safe_url
from .sentiment import aggregate_evidence, detect_spike, score_headline


@dataclass
class Article:
    headline: str
    link: str = ""
    source: str = ""
    pub_date: str = ""          # ISO string; "" = undated (never treated as now)

    @property
    def hash(self) -> str:
        key = normalize_text(self.headline) + "|" + (self.link or "").strip().lower()
        return hashlib.sha256(key.encode()).hexdigest()[:24]


class FixtureFetcher:
    """Offline fetcher for tests/demo. articles: list[Article|dict]."""
    def __init__(self, articles, fail=False):
        self.articles, self.fail = articles, fail

    def fetch(self) -> list[Article]:
        if self.fail:
            raise ConnectionError("fixture fetch failure")
        return [a if isinstance(a, Article) else Article(**a) for a in self.articles]


class RSSFetcher:
    """Stdlib RSS/Atom fetcher (urllib + ElementTree). Only runs when called
    explicitly (e.g. Refresh button) — never at import or in tests."""
    def __init__(self, feeds=None, timeout=10, opener=None):
        # feeds: list of urls or {"name","url"} dicts (config default)
        raw = feeds if feeds is not None else RSS_FEED_SOURCES
        self.feeds = [{"name": f.get("name") or "", "url": f["url"]}
                      if isinstance(f, dict) else {"name": "", "url": f}
                      for f in raw]
        self.timeout = timeout
        self._opener = opener  # injectable for offline tests
        self.last_errors: list[str] = []
        self.feed_results: list[dict] = []

    def fetch(self) -> list[Article]:
        import urllib.request
        import xml.etree.ElementTree as ET
        out, errors = [], []
        self.feed_results = []
        for feed in self.feeds:
            url = feed["url"]
            before = len(out)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "StockSense/0.2"})
                opener = self._opener or urllib.request.urlopen
                with opener(req, timeout=self.timeout) as resp:
                    root = ET.fromstring(resp.read())
            except Exception as exc:  # one bad feed must not kill the run
                errors.append(f"{feed['name'] or url}: {exc}")
                self.feed_results.append({"name": feed["name"] or url, "url": url,
                                          "ok": False, "articles": 0, "error": str(exc)})
                continue
            source = feed["name"] or re.sub(r"^https?://(www\.)?", "", url).split("/")[0]
            for item in root.iter():
                if not item.tag.endswith(("item", "entry")):
                    continue
                def text_of(*names):
                    for child in item:
                        if child.tag.split("}")[-1] in names:
                            if child.text and child.text.strip():
                                return child.text.strip()
                            if child.get("href"):
                                return child.get("href")
                    return ""
                headline = text_of("title")
                if not headline:
                    continue
                out.append(Article(headline=headline, link=text_of("link"),
                                   source=source,
                                   pub_date=_parse_date(text_of("pubDate", "published", "updated"))))
            self.feed_results.append({"name": source, "url": url, "ok": True,
                                      "articles": len(out) - before, "error": ""})
        self.last_errors = errors
        if not out and errors:
            raise ConnectionError("; ".join(errors))
        return out


def _parse_date(value: str) -> str:
    if not value:
        return ""
    try:
        return parsedate_to_datetime(value).astimezone(timezone.utc).isoformat()
    except Exception:
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat()
        except Exception:
            return ""


DEMO_ARTICLES = [
    {"headline": "Reliance Industries profit jumps as retail growth beats estimates",
     "link": "https://example.com/demo/reliance-1", "source": "demo-fixture",
     "pub_date": "2026-12-22T09:00:00+00:00"},
    {"headline": "TCS wins large deal; strong order growth reported",
     "link": "https://example.com/demo/tcs-1", "source": "demo-fixture",
     "pub_date": "2026-12-22T08:30:00+00:00"},
    {"headline": "SBI Cards profit rises on higher spending",
     "link": "https://example.com/demo/sbicard-1", "source": "demo-fixture",
     "pub_date": "2026-12-21T10:00:00+00:00"},
    {"headline": "State Bank of India shares fall after weak update",
     "link": "https://example.com/demo/sbin-1", "source": "demo-fixture",
     "pub_date": "2026-12-21T11:00:00+00:00"},
    {"headline": "ITC Limited announces dividend; hotels demerger update",
     "link": "https://example.com/demo/itc-1", "source": "demo-fixture",
     "pub_date": "2026-12-20T09:00:00+00:00"},
]


def run_ingestion(fetcher, universe=None, path=None, now=None) -> dict:
    """Run one ingestion. Returns run report; published data survives failures."""
    db.init_db(path)
    universe = universe or default_universe()
    now = now or datetime.now(timezone.utc)
    started = now.isoformat()
    with db.get_connection(path) as conn:
        run_id = conn.execute(
            "INSERT INTO ingestion_runs (started_at,status) VALUES (?,?)",
            (started, "running")).lastrowid

    def finish(status, fetched=0, staged=0, published=0, duplicates=0, error=""):
        with db.get_connection(path) as conn:
            conn.execute("""UPDATE ingestion_runs SET finished_at=?,status=?,fetched=?,
              staged=?,published=?,duplicates=?,error=? WHERE id=?""",
              (datetime.now(timezone.utc).isoformat(), status, fetched, staged,
               published, duplicates, error[:500], run_id))
        return {"run_id": run_id, "status": status, "fetched": fetched,
                "staged": staged, "published": published, "duplicates": duplicates,
                "error": error,
                "feed_errors": list(getattr(fetcher, "last_errors", []) or []),
                "feed_results": list(getattr(fetcher, "feed_results", []) or [])}

    try:
        articles = fetcher.fetch()
    except Exception as exc:
        return finish("failed", error=f"fetch failed, last-known-good kept: {exc}")
    if not articles:
        return finish("failed", error="fetch returned no articles, last-known-good kept")

    # Match + score + dedupe within this batch (same story, several feeds).
    seen, staged_rows, dupes = set(), [], 0
    for art in articles:
        if not art.headline.strip():
            continue
        scored = score_headline(art.headline)
        for m in universe.match_stocks(art.headline):
            key = (art.hash, m.symbol)
            if key in seen:
                dupes += 1
                continue
            seen.add(key)
            staged_rows.append((art.hash, m.symbol, art.headline.strip(),
                                scored["label"], scored["score"], art.pub_date,
                                art.source, safe_url(art.link), m.confidence,
                                m.relevance, scored["explanation"], started))
    if not staged_rows:
        return finish("failed", fetched=len(articles), duplicates=dupes,
                      error="no headlines matched the universe, last-known-good kept")

    # Stage, then publish atomically in ONE transaction.
    try:
        with db.get_connection(path) as conn:
            conn.execute("DELETE FROM news_staging")
            conn.executemany("""INSERT INTO news_staging (article_hash,stock_ticker,
              headline,sentiment,sentiment_score,pub_date,source,source_link,
              match_confidence,relevance,explanation,fetched_at)
              VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", staged_rows)
            before = conn.total_changes
            conn.execute("""INSERT OR IGNORE INTO news (stock_ticker,headline,sentiment,
              sentiment_score,pub_date,source_link,source,match_confidence,relevance,
              explanation,article_hash)
              SELECT stock_ticker,headline,sentiment,sentiment_score,pub_date,
              source_link,source,match_confidence,relevance,explanation,article_hash
              FROM news_staging""")
            published = conn.total_changes - before
            dupes += len(staged_rows) - published
            affected = [r[0] for r in conn.execute(
                "SELECT DISTINCT stock_ticker FROM news_staging")]
            conn.execute("DELETE FROM news_staging")
            for ticker in affected:
                _recompute_summary(conn, ticker, now)
    except Exception as exc:
        return finish("failed", fetched=len(articles), staged=len(staged_rows),
                      duplicates=dupes, error=f"publish rolled back: {exc}")
    return finish("ok", fetched=len(articles), staged=len(staged_rows),
                  published=published, duplicates=dupes)


def _evidence_rows(conn, ticker, now):
    cutoff = now.timestamp() - NEWS_WINDOW_DAYS * 86400
    rows = []
    for r in conn.execute("""SELECT headline,sentiment AS label,sentiment_score AS score,
        pub_date,source,source_link,match_confidence,relevance,explanation
        FROM news WHERE stock_ticker=? ORDER BY pub_date DESC""", (ticker,)):
        d = dict(r)
        try:
            ts = datetime.fromisoformat(str(d["pub_date"]).replace("Z", "+00:00")).timestamp()
            if ts < cutoff:
                continue
        except Exception:
            pass  # undated kept, but aged in aggregation
        rows.append(d)
    return rows


def _recompute_summary(conn, ticker, now):
    rows = _evidence_rows(conn, ticker, now)
    agg = aggregate_evidence(rows, now=now)
    today = now.date().isoformat()
    today_count = sum(1 for r in rows if str(r.get("pub_date") or "")[:10] == today)
    history = [r[0] for r in conn.execute(
        "SELECT article_count FROM sentiment_history WHERE stock_ticker=? AND day<? "
        "ORDER BY day DESC LIMIT 14", (ticker, today))]
    spike = detect_spike(today_count, history, SPIKE_THRESHOLD)
    conn.execute("""INSERT INTO stock_summary (stock_ticker,positive_count,negative_count,
      neutral_count,sentiment_score,conclusion,alert,last_updated,confidence)
      VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(stock_ticker) DO UPDATE SET
      positive_count=excluded.positive_count,negative_count=excluded.negative_count,
      neutral_count=excluded.neutral_count,sentiment_score=excluded.sentiment_score,
      conclusion=excluded.conclusion,alert=excluded.alert,
      last_updated=excluded.last_updated,confidence=excluded.confidence""",
      (ticker, agg["positive_count"], agg["negative_count"], agg["neutral_count"],
       agg["score"], agg["conclusion"], 1 if spike["is_spike"] else 0,
       now.isoformat(), agg["confidence"]))
    conn.execute("""INSERT INTO sentiment_history (stock_ticker,day,sentiment_score,
      article_count,positive_count,negative_count,confidence) VALUES (?,?,?,?,?,?,?)
      ON CONFLICT(stock_ticker,day) DO UPDATE SET sentiment_score=excluded.sentiment_score,
      article_count=excluded.article_count,positive_count=excluded.positive_count,
      negative_count=excluded.negative_count,confidence=excluded.confidence""",
      (ticker, today, agg["score"], today_count, agg["positive_count"],
       agg["negative_count"], agg["confidence"]))
    return agg


def get_evidence(ticker, path=None, limit=30) -> list[dict]:
    db.init_db(path)
    with db.get_connection(path) as conn:
        return [dict(r) for r in conn.execute(
            """SELECT headline,sentiment AS label,sentiment_score AS score,pub_date,
               source,source_link,match_confidence,relevance,explanation
               FROM news WHERE stock_ticker=? ORDER BY pub_date DESC LIMIT ?""",
            (ticker.upper(), limit))]


def get_sentiment_history(ticker, path=None, days=30) -> list[dict]:
    db.init_db(path)
    with db.get_connection(path) as conn:
        rows = [dict(r) for r in conn.execute(
            """SELECT day,sentiment_score,article_count,positive_count,negative_count,
               confidence FROM sentiment_history WHERE stock_ticker=?
               ORDER BY day DESC LIMIT ?""", (ticker.upper(), days))]
    return list(reversed(rows))


def last_run(path=None):
    db.init_db(path)
    with db.get_connection(path) as conn:
        row = conn.execute("SELECT * FROM ingestion_runs ORDER BY id DESC LIMIT 1").fetchone()
    return dict(row) if row else None
