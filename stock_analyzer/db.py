"""
db.py — All database operations.
Tables: news, stock_summary, watchlist, portfolio, price_alerts
"""
import sqlite3
from datetime import datetime
from config import DB_NAME


def get_connection():
    return sqlite3.connect(DB_NAME)


def init_db():
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS news (
        id INTEGER PRIMARY KEY AUTOINCREMENT, stock_ticker TEXT, headline TEXT,
        sentiment TEXT, sentiment_score REAL DEFAULT 50, ai_summary TEXT DEFAULT '',
        pub_date TEXT, source_link TEXT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS stock_summary (
        stock_ticker TEXT PRIMARY KEY, positive_count INTEGER DEFAULT 0,
        negative_count INTEGER DEFAULT 0, neutral_count INTEGER DEFAULT 0,
        sentiment_score REAL DEFAULT 50, conclusion TEXT DEFAULT 'Neutral',
        alert INTEGER DEFAULT 0, last_updated TEXT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS watchlist (
        stock_ticker TEXT PRIMARY KEY, added_date TEXT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS portfolio (
        id INTEGER PRIMARY KEY AUTOINCREMENT, stock_ticker TEXT,
        quantity REAL, buy_price REAL, buy_date TEXT, added_date TEXT)""")
    cur.execute("""CREATE TABLE IF NOT EXISTS price_alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT, stock_ticker TEXT,
        target_price REAL, direction TEXT, created_date TEXT, triggered INTEGER DEFAULT 0)""")
    for table, cols in {
        "news":          [("sentiment_score","REAL DEFAULT 50"),("ai_summary","TEXT DEFAULT ''")],
        "stock_summary": [("sentiment_score","REAL DEFAULT 50"),("alert","INTEGER DEFAULT 0")],
    }.items():
        for col, defn in cols:
            try: cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {defn}")
            except: pass
    conn.commit(); conn.close()


def clear_news_table():
    conn = get_connection()
    conn.execute("DELETE FROM news"); conn.commit(); conn.close()

def insert_news(ticker, headline, sentiment, score, pub_date, link, ai_summary=""):
    conn = get_connection()
    conn.execute("INSERT INTO news (stock_ticker,headline,sentiment,sentiment_score,ai_summary,pub_date,source_link) VALUES (?,?,?,?,?,?,?)",
                 (ticker, headline, sentiment, score, ai_summary, str(pub_date), link))
    conn.commit(); conn.close()

def get_news_for_stock(ticker):
    conn = get_connection(); cur = conn.cursor()
    cur.execute("SELECT headline,sentiment,sentiment_score,pub_date,source_link,ai_summary FROM news WHERE stock_ticker=? ORDER BY pub_date DESC", (ticker,))
    rows = cur.fetchall(); conn.close(); return rows

def upsert_summary(ticker, pos, neg, neu, score, conclusion, alert):
    conn = get_connection()
    conn.execute("""INSERT INTO stock_summary (stock_ticker,positive_count,negative_count,neutral_count,sentiment_score,conclusion,alert,last_updated)
        VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(stock_ticker) DO UPDATE SET positive_count=excluded.positive_count,
        negative_count=excluded.negative_count, neutral_count=excluded.neutral_count,
        sentiment_score=excluded.sentiment_score, conclusion=excluded.conclusion,
        alert=excluded.alert, last_updated=excluded.last_updated""",
        (ticker, pos, neg, neu, score, conclusion, alert, str(datetime.now())))
    conn.commit(); conn.close()

def get_all_summaries():
    conn = get_connection(); cur = conn.cursor()
    cur.execute("SELECT * FROM stock_summary ORDER BY positive_count DESC")
    rows = cur.fetchall(); conn.close(); return rows

def get_summary_for_stock(ticker):
    conn = get_connection(); cur = conn.cursor()
    cur.execute("SELECT * FROM stock_summary WHERE stock_ticker=?", (ticker,))
    row = cur.fetchone(); conn.close(); return row

def get_alerts():
    conn = get_connection(); cur = conn.cursor()
    cur.execute("SELECT stock_ticker,negative_count,positive_count,sentiment_score FROM stock_summary WHERE alert=1 ORDER BY negative_count DESC")
    rows = cur.fetchall(); conn.close(); return rows

def add_to_watchlist(ticker):
    conn = get_connection()
    try: conn.execute("INSERT INTO watchlist (stock_ticker,added_date) VALUES (?,?)", (ticker, str(datetime.now()))); conn.commit()
    except: pass
    conn.close()

def remove_from_watchlist(ticker):
    conn = get_connection()
    conn.execute("DELETE FROM watchlist WHERE stock_ticker=?", (ticker,)); conn.commit(); conn.close()

def get_watchlist():
    conn = get_connection(); cur = conn.cursor()
    cur.execute("SELECT stock_ticker,added_date FROM watchlist ORDER BY added_date DESC")
    rows = cur.fetchall(); conn.close(); return rows

def is_in_watchlist(ticker):
    conn = get_connection(); cur = conn.cursor()
    cur.execute("SELECT 1 FROM watchlist WHERE stock_ticker=?", (ticker,))
    result = cur.fetchone(); conn.close(); return result is not None

def add_to_portfolio(ticker, qty, buy_price, buy_date):
    conn = get_connection()
    conn.execute("INSERT INTO portfolio (stock_ticker,quantity,buy_price,buy_date,added_date) VALUES (?,?,?,?,?)",
                 (ticker, qty, buy_price, str(buy_date), str(datetime.now())))
    conn.commit(); conn.close()

def get_portfolio():
    conn = get_connection(); cur = conn.cursor()
    cur.execute("SELECT * FROM portfolio ORDER BY added_date DESC")
    rows = cur.fetchall(); conn.close(); return rows

def remove_from_portfolio(row_id):
    conn = get_connection()
    conn.execute("DELETE FROM portfolio WHERE id=?", (row_id,)); conn.commit(); conn.close()

def add_price_alert(ticker, target_price, direction):
    conn = get_connection()
    conn.execute("INSERT INTO price_alerts (stock_ticker,target_price,direction,created_date,triggered) VALUES (?,?,?,?,0)",
                 (ticker, target_price, direction, str(datetime.now())))
    conn.commit(); conn.close()

def get_active_alerts():
    conn = get_connection(); cur = conn.cursor()
    cur.execute("SELECT * FROM price_alerts WHERE triggered=0")
    rows = cur.fetchall(); conn.close(); return rows

def mark_triggered(alert_id):
    conn = get_connection()
    conn.execute("UPDATE price_alerts SET triggered=1 WHERE id=?", (alert_id,)); conn.commit(); conn.close()

def delete_price_alert(alert_id):
    conn = get_connection()
    conn.execute("DELETE FROM price_alerts WHERE id=?", (alert_id,)); conn.commit(); conn.close()