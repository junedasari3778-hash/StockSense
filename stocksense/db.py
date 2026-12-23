"""SQLite layer (clean rebuild). Phase 4 adds local user accounts and
user_id isolation for watchlists/alerts/portfolio/saved screens.
user_id=0 is the local guest (pre-auth rows migrate to it)."""
from __future__ import annotations
import os, sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "stocksense.db"

def db_path(path=None) -> str:
    return str(path or os.environ.get("STOCKSENSE_DB") or DEFAULT_DB)

def get_connection(path=None) -> sqlite3.Connection:
    p = db_path(path)
    if p != ":memory:":
        Path(p).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db(path=None) -> None:
    with get_connection(path) as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS news (
          id INTEGER PRIMARY KEY AUTOINCREMENT, stock_ticker TEXT NOT NULL,
          headline TEXT NOT NULL, sentiment TEXT, sentiment_score REAL DEFAULT 50,
          ai_summary TEXT DEFAULT '', pub_date TEXT, source_link TEXT,
          UNIQUE(stock_ticker, headline, source_link));
        CREATE TABLE IF NOT EXISTS stock_summary (
          stock_ticker TEXT PRIMARY KEY, positive_count INTEGER DEFAULT 0,
          negative_count INTEGER DEFAULT 0, neutral_count INTEGER DEFAULT 0,
          sentiment_score REAL DEFAULT 50, conclusion TEXT DEFAULT 'Neutral',
          alert INTEGER DEFAULT 0, last_updated TEXT);
        CREATE TABLE IF NOT EXISTS watchlist (stock_ticker TEXT PRIMARY KEY, added_date TEXT);
        CREATE TABLE IF NOT EXISTS portfolio (
          id INTEGER PRIMARY KEY AUTOINCREMENT, stock_ticker TEXT, quantity REAL,
          buy_price REAL, buy_date TEXT, added_date TEXT);
        CREATE TABLE IF NOT EXISTS price_alerts (
          id INTEGER PRIMARY KEY AUTOINCREMENT, stock_ticker TEXT, target_price REAL,
          direction TEXT, created_date TEXT, triggered INTEGER DEFAULT 0);
        CREATE INDEX IF NOT EXISTS idx_news_ticker_date ON news(stock_ticker, pub_date DESC);
        CREATE INDEX IF NOT EXISTS idx_alerts_active ON price_alerts(triggered);
        -- Phase 2: safe ingestion + sentiment history
        CREATE TABLE IF NOT EXISTS news_staging (
          id INTEGER PRIMARY KEY AUTOINCREMENT, article_hash TEXT NOT NULL,
          stock_ticker TEXT NOT NULL, headline TEXT NOT NULL, sentiment TEXT,
          sentiment_score REAL DEFAULT 50, pub_date TEXT, source TEXT DEFAULT '',
          source_link TEXT, match_confidence REAL DEFAULT 0, relevance REAL DEFAULT 0,
          explanation TEXT DEFAULT '', fetched_at TEXT);
        CREATE TABLE IF NOT EXISTS ingestion_runs (
          id INTEGER PRIMARY KEY AUTOINCREMENT, started_at TEXT, finished_at TEXT,
          status TEXT, fetched INTEGER DEFAULT 0, staged INTEGER DEFAULT 0,
          published INTEGER DEFAULT 0, duplicates INTEGER DEFAULT 0, error TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS sentiment_history (
          id INTEGER PRIMARY KEY AUTOINCREMENT, stock_ticker TEXT NOT NULL,
          day TEXT NOT NULL, sentiment_score REAL, article_count INTEGER DEFAULT 0,
          positive_count INTEGER DEFAULT 0, negative_count INTEGER DEFAULT 0,
          confidence REAL DEFAULT 0, UNIQUE(stock_ticker, day));
        CREATE INDEX IF NOT EXISTS idx_history_ticker_day
          ON sentiment_history(stock_ticker, day DESC);
        -- Phase 3: free premium-style features (single-user/local; auth +
        -- user_id isolation required before any public deployment)
        CREATE TABLE IF NOT EXISTS watchlists (
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL,
          created_date TEXT);
        CREATE TABLE IF NOT EXISTS watchlist_items (
          watchlist_id INTEGER NOT NULL REFERENCES watchlists(id) ON DELETE CASCADE,
          stock_ticker TEXT NOT NULL, added_date TEXT, note TEXT DEFAULT '',
          PRIMARY KEY (watchlist_id, stock_ticker));
        CREATE TABLE IF NOT EXISTS alerts (
          id INTEGER PRIMARY KEY AUTOINCREMENT, stock_ticker TEXT NOT NULL,
          kind TEXT NOT NULL,  -- price_above|price_below|sentiment_above|sentiment_below|rsi_above|rsi_below|ma_cross_up|ma_cross_down
          threshold REAL, active INTEGER DEFAULT 1, created_date TEXT,
          last_triggered_at TEXT, last_value REAL);
        CREATE TABLE IF NOT EXISTS saved_screens (
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL,
          filters_json TEXT NOT NULL, columns_json TEXT DEFAULT '[]',
          created_date TEXT);
        CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY AUTOINCREMENT, stock_ticker TEXT DEFAULT '',
          event_type TEXT NOT NULL, title TEXT NOT NULL, event_date TEXT NOT NULL,
          source TEXT DEFAULT '', is_demo INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS ipos (
          id INTEGER PRIMARY KEY AUTOINCREMENT, company_name TEXT NOT NULL,
          symbol TEXT DEFAULT '', open_date TEXT, close_date TEXT,
          price_band TEXT DEFAULT '', lot_size INTEGER, exchange TEXT DEFAULT 'NSE',
          source TEXT DEFAULT '', is_demo INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
          password_hash TEXT NOT NULL, salt TEXT NOT NULL, created_date TEXT);
        CREATE TABLE IF NOT EXISTS fundamentals (
          id INTEGER PRIMARY KEY AUTOINCREMENT, stock_ticker TEXT NOT NULL,
          as_of_date TEXT NOT NULL, market_cap_cr REAL, pe REAL, pb REAL,
          roe_pct REAL, roce_pct REAL, debt_equity REAL, dividend_yield_pct REAL,
          revenue_growth_pct REAL, profit_growth_pct REAL,
          promoter_holding_pct REAL, source TEXT DEFAULT '', is_demo INTEGER DEFAULT 0,
          UNIQUE(stock_ticker, as_of_date, source));
        CREATE INDEX IF NOT EXISTS idx_fund_ticker ON fundamentals(stock_ticker, as_of_date DESC);
        """)
        # Column migrations for Phase 2 evidence fields on existing DBs.
        cols = {r[1] for r in conn.execute("PRAGMA table_info(news)")}
        for col, decl in [("source", "TEXT DEFAULT ''"),
                          ("match_confidence", "REAL DEFAULT 0"),
                          ("relevance", "REAL DEFAULT 0"),
                          ("explanation", "TEXT DEFAULT ''"),
                          ("article_hash", "TEXT DEFAULT ''")]:
            if col not in cols:
                conn.execute(f"ALTER TABLE news ADD COLUMN {col} {decl}")
        cols = {r[1] for r in conn.execute("PRAGMA table_info(stock_summary)")}
        if "confidence" not in cols:
            conn.execute("ALTER TABLE stock_summary ADD COLUMN confidence REAL DEFAULT 0")
        # Phase 4: user_id isolation (migration-safe; old rows -> guest 0).
        for table in ("watchlists", "alerts", "saved_screens", "portfolio",
                      "price_alerts", "watchlist"):
            tcols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
            if tcols and "user_id" not in tcols:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN user_id INTEGER DEFAULT 0")
        # Replace global UNIQUE(name) with UNIQUE(user_id,name) where needed.
        for table, ddl in (
            ("watchlists", "CREATE TABLE watchlists_new (id INTEGER PRIMARY KEY "
             "AUTOINCREMENT, name TEXT NOT NULL, created_date TEXT, "
             "user_id INTEGER DEFAULT 0, UNIQUE(user_id, name))"),
            ("saved_screens", "CREATE TABLE saved_screens_new (id INTEGER PRIMARY KEY "
             "AUTOINCREMENT, name TEXT NOT NULL, filters_json TEXT NOT NULL, "
             "columns_json TEXT DEFAULT '[]', created_date TEXT, "
             "user_id INTEGER DEFAULT 0, UNIQUE(user_id, name))"),
        ):
            row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' "
                               "AND name=?", (table,)).fetchone()
            if row and "UNIQUE(user_id" not in row[0] and "name TEXT UNIQUE" in row[0]:
                cols = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
                conn.execute(ddl)
                conn.execute(f"INSERT OR IGNORE INTO {table}_new ({','.join(cols)}) "
                             f"SELECT {','.join(cols)} FROM {table}")
                conn.execute(f"DROP TABLE {table}")
                conn.execute(f"ALTER TABLE {table}_new RENAME TO {table}")
        for idx, ddl in (
            ("idx_watchlists_user", "CREATE INDEX IF NOT EXISTS idx_watchlists_user ON watchlists(user_id)"),
            ("idx_alerts_user", "CREATE INDEX IF NOT EXISTS idx_alerts_user ON alerts(user_id, active)"),
            ("idx_portfolio_user", "CREATE INDEX IF NOT EXISTS idx_portfolio_user ON portfolio(user_id)"),
            ("idx_screens_user", "CREATE INDEX IF NOT EXISTS idx_screens_user ON saved_screens(user_id)"),
        ):
            conn.execute(ddl)

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()

def upsert_summary(ticker, pos, neg, neu, score, conclusion, alert=0, path=None, confidence=0.0):
    init_db(path)
    with get_connection(path) as conn:
        conn.execute("""INSERT INTO stock_summary
          (stock_ticker,positive_count,negative_count,neutral_count,sentiment_score,conclusion,alert,last_updated,confidence)
          VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(stock_ticker) DO UPDATE SET
          positive_count=excluded.positive_count, negative_count=excluded.negative_count,
          neutral_count=excluded.neutral_count, sentiment_score=excluded.sentiment_score,
          conclusion=excluded.conclusion, alert=excluded.alert, last_updated=excluded.last_updated, confidence=excluded.confidence""",
          (ticker.upper(), pos, neg, neu, score, conclusion, alert, _now(), confidence))

def get_summary_for_stock(ticker, path=None):
    init_db(path)
    with get_connection(path) as conn:
        row = conn.execute("SELECT * FROM stock_summary WHERE stock_ticker=?",
                           (ticker.upper(),)).fetchone()
    return dict(row) if row else None

def has_any_summary(ticker=None, path=None) -> bool:
    """True if any summary exists, or (with ticker) one exists for that stock."""
    init_db(path)
    with get_connection(path) as conn:
        if ticker:
            row = conn.execute("SELECT 1 FROM stock_summary WHERE stock_ticker=? LIMIT 1",
                               (ticker.upper(),)).fetchone()
        else:
            row = conn.execute("SELECT 1 FROM stock_summary LIMIT 1").fetchone()
    return row is not None

def get_summary_or_default(ticker, path=None) -> dict:
    """Summary dict for a stock; neutral, clearly-flagged default if no news yet.
    `has_news=False` distinguishes 'no evidence' from genuinely neutral coverage."""
    row = get_summary_for_stock(ticker, path)
    if row:
        total = row["positive_count"] + row["negative_count"] + row["neutral_count"]
        return {**row, "has_news": total > 0, "article_count": total}
    return {"stock_ticker": ticker.upper(), "positive_count": 0, "negative_count": 0,
            "neutral_count": 0, "sentiment_score": 50.0, "conclusion": "Neutral",
            "alert": 0, "last_updated": None, "has_news": False, "article_count": 0,
            "confidence": 0.0}

def get_all_summaries(path=None) -> list[dict]:
    init_db(path)
    with get_connection(path) as conn:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM stock_summary ORDER BY sentiment_score DESC")]

def insert_news(ticker, headline, sentiment, score, pub_date, link, ai_summary="", path=None):
    init_db(path)
    with get_connection(path) as conn:
        conn.execute("""INSERT OR IGNORE INTO news
          (stock_ticker,headline,sentiment,sentiment_score,ai_summary,pub_date,source_link)
          VALUES (?,?,?,?,?,?,?)""",
          (ticker.upper(), headline, sentiment, score, ai_summary, str(pub_date), link))
