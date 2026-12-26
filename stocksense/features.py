"""Phase 3-4: 12 free premium-style features with user isolation.

Screener+saved screens, custom columns+CSV, multiple watchlists, in-app
alerts, peer/sector (analysis.py), scorecards (analysis.py), risk checklist
(analysis.py), manual portfolio, events calendar, IPO pages, PDF snapshot,
ad-free core (app.py). Auth + user_id isolation is still required before any
Phase 4: every user-owned function takes user_id (0 = local guest).
"""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone

from . import analysis, db, technicals
from .nse_universe import default_universe
from .stock_data import get_chart_data

SCREENER_COLUMNS = ["symbol", "company", "sector", "last_close", "change_pct",
                    "return_1m_pct", "rsi_14", "avg_volume", "sentiment_score",
                    "articles", "confidence"]


def _now():
    return datetime.now(timezone.utc).isoformat()


# ── Screener ────────────────────────────────────────────────────────────────
def screener_rows(universe=None, path=None, provider=None, limit=None) -> list[dict]:
    universe = universe or default_universe()
    secs = universe.securities[:limit] if limit else universe.securities
    rows = []
    for sec in secs:
        chart = get_chart_data(sec.symbol, "3M", provider=provider)
        tech = technicals.analyse(chart["candles"])
        summ = db.get_summary_or_default(sec.symbol, path)
        rows.append({"symbol": sec.symbol, "company": sec.company_name,
                     "sector": sec.sector or "Unclassified",
                     "last_close": tech.get("last_close"),
                     "change_pct": tech.get("change_pct"),
                     "return_1m_pct": tech.get("returns_pct", {}).get("1m"),
                     "rsi_14": tech.get("rsi_14"),
                     "avg_volume": tech.get("avg_volume"),
                     "sentiment_score": summ["sentiment_score"] if summ["has_news"] else None,
                     "articles": summ["article_count"],
                     "confidence": summ.get("confidence", 0.0),
                     "provider": chart["provider"]})
    return rows


def apply_screen(rows, filters: dict) -> list[dict]:
    """filters: {column: {min, max, equals}} — unknown columns ignored."""
    out = []
    for row in rows:
        ok = True
        for col, rule in (filters or {}).items():
            if col not in row or not isinstance(rule, dict):
                continue
            val = row[col]
            if "equals" in rule and str(val).lower() != str(rule["equals"]).lower():
                ok = False
            if "min" in rule and (val is None or val < rule["min"]):
                ok = False
            if "max" in rule and (val is None or val > rule["max"]):
                ok = False
        if ok:
            out.append(row)
    return out


def rows_to_csv(rows, columns=None) -> str:
    cols = [c for c in (columns or SCREENER_COLUMNS) if c in SCREENER_COLUMNS] \
        or SCREENER_COLUMNS
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def save_screen(name, filters, columns=None, path=None, user_id=0):
    db.init_db(path)
    with db.get_connection(path) as conn:
        conn.execute("""INSERT INTO saved_screens (name,filters_json,columns_json,created_date,user_id)
          VALUES (?,?,?,?,?) ON CONFLICT(user_id,name) DO UPDATE SET
          filters_json=excluded.filters_json, columns_json=excluded.columns_json""",
          (name, json.dumps(filters or {}), json.dumps(columns or []), _now(), user_id))
    return get_saved_screen(name, path, user_id=user_id)


def get_saved_screen(name, path=None, user_id=0):
    db.init_db(path)
    with db.get_connection(path) as conn:
        row = conn.execute("SELECT * FROM saved_screens WHERE name=? AND user_id=?", (name, user_id)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["filters"] = json.loads(d.pop("filters_json") or "{}")
    d["columns"] = json.loads(d.pop("columns_json") or "[]")
    return d


def list_saved_screens(path=None, user_id=0):
    db.init_db(path)
    with db.get_connection(path) as conn:
        return [dict(r) for r in conn.execute(
            "SELECT id,name,created_date,user_id FROM saved_screens WHERE user_id=? ORDER BY name", (user_id,))]


def delete_saved_screen(name, path=None, user_id=0):
    db.init_db(path)
    with db.get_connection(path) as conn:
        conn.execute("DELETE FROM saved_screens WHERE name=? AND user_id=?", (name, user_id))


# ── Watchlists (multiple, generous) ─────────────────────────────────────────
def create_watchlist(name, path=None, user_id=0):
    db.init_db(path)
    with db.get_connection(path) as conn:
        conn.execute("INSERT OR IGNORE INTO watchlists (name,created_date,user_id) VALUES (?,?,?)",
                     (name, _now(), user_id))
        row = conn.execute("SELECT * FROM watchlists WHERE name=? AND user_id=?", (name, user_id)).fetchone()
    return dict(row)


def list_watchlists(path=None, user_id=0):
    db.init_db(path)
    with db.get_connection(path) as conn:
        return [dict(r) for r in conn.execute(
            """SELECT w.*, COUNT(i.stock_ticker) AS items FROM watchlists w
               LEFT JOIN watchlist_items i ON i.watchlist_id=w.id
               WHERE w.user_id=? GROUP BY w.id ORDER BY w.name""", (user_id,))]


def _owns_watchlist(conn, watchlist_id, user_id):
    return conn.execute("SELECT 1 FROM watchlists WHERE id=? AND user_id=?",
                        (watchlist_id, user_id)).fetchone() is not None

def watchlist_add(watchlist_id, symbol, note="", path=None, user_id=0):
    db.init_db(path)
    with db.get_connection(path) as conn:
        if not _owns_watchlist(conn, watchlist_id, user_id):
            raise PermissionError("Watchlist does not belong to this user.")
        conn.execute("""INSERT OR IGNORE INTO watchlist_items
          (watchlist_id,stock_ticker,added_date,note) VALUES (?,?,?,?)""",
          (watchlist_id, symbol.upper(), _now(), note))


def watchlist_remove(watchlist_id, symbol, path=None, user_id=0):
    db.init_db(path)
    with db.get_connection(path) as conn:
        if not _owns_watchlist(conn, watchlist_id, user_id):
            raise PermissionError("Watchlist does not belong to this user.")
        conn.execute("DELETE FROM watchlist_items WHERE watchlist_id=? AND stock_ticker=?",
                     (watchlist_id, symbol.upper()))


def watchlist_items(watchlist_id, universe=None, path=None, provider=None, user_id=0):
    db.init_db(path)
    universe = universe or default_universe()
    with db.get_connection(path) as conn:
        if not _owns_watchlist(conn, watchlist_id, user_id):
            raise PermissionError("Watchlist does not belong to this user.")
        items = [dict(r) for r in conn.execute(
            "SELECT * FROM watchlist_items WHERE watchlist_id=? ORDER BY stock_ticker",
            (watchlist_id,))]
    for it in items:
        sec = universe.get(it["stock_ticker"])
        chart = get_chart_data(it["stock_ticker"], "1M", provider=provider)
        tech = technicals.analyse(chart["candles"])
        summ = db.get_summary_or_default(it["stock_ticker"], path)
        it.update({"company": sec.company_name if sec else it["stock_ticker"],
                   "last_close": tech.get("last_close"),
                   "change_pct": tech.get("change_pct"), "rsi_14": tech.get("rsi_14"),
                   "sentiment_score": summ["sentiment_score"] if summ["has_news"] else None,
                   "articles": summ["article_count"], "provider": chart["provider"]})
    return items


# ── Alerts (in-app) ─────────────────────────────────────────────────────────
ALERT_KINDS = ("price_above", "price_below", "sentiment_above", "sentiment_below",
               "rsi_above", "rsi_below", "ma_cross_up", "ma_cross_down")


def create_alert(symbol, kind, threshold=None, path=None, user_id=0):
    if kind not in ALERT_KINDS:
        raise ValueError(f"kind must be one of {ALERT_KINDS}")
    db.init_db(path)
    with db.get_connection(path) as conn:
        cur = conn.execute("""INSERT INTO alerts (stock_ticker,kind,threshold,created_date,user_id)
          VALUES (?,?,?,?,?)""", (symbol.upper(), kind, threshold, _now(), user_id))
        return cur.lastrowid


def list_alerts(path=None, active_only=False, user_id=None):
    db.init_db(path)
    clauses, params = [], []
    if active_only:
        clauses.append("active=1")
    if user_id is not None:
        clauses.append("user_id=?"); params.append(user_id)
    q = "SELECT * FROM alerts" + (" WHERE " + " AND ".join(clauses) if clauses else "") + " ORDER BY id DESC"
    with db.get_connection(path) as conn:
        return [dict(r) for r in conn.execute(q, params)]


def delete_alert(alert_id, path=None, user_id=0):
    db.init_db(path)
    with db.get_connection(path) as conn:
        conn.execute("DELETE FROM alerts WHERE id=? AND user_id=?", (alert_id, user_id))


def evaluate_alerts(path=None, provider=None, user_id=None) -> list[dict]:
    """Check active alerts against current (demo/delayed) data. In-app only."""
    triggered = []
    for alert in list_alerts(path, active_only=True, user_id=user_id):
        chart = get_chart_data(alert["stock_ticker"], "3M", provider=provider)
        tech = technicals.analyse(chart["candles"])
        summ = db.get_summary_or_default(alert["stock_ticker"], path)
        kind, thr = alert["kind"], alert["threshold"]
        value, hit = None, False
        if kind in ("price_above", "price_below"):
            value = tech.get("last_close")
            hit = value is not None and thr is not None and \
                (value >= thr if kind == "price_above" else value <= thr)
        elif kind in ("sentiment_above", "sentiment_below"):
            value = summ["sentiment_score"] if summ["has_news"] else None
            hit = value is not None and thr is not None and \
                (value >= thr if kind == "sentiment_above" else value <= thr)
        elif kind in ("rsi_above", "rsi_below"):
            value = tech.get("rsi_14")
            hit = value is not None and thr is not None and \
                (value >= thr if kind == "rsi_above" else value <= thr)
        elif kind in ("ma_cross_up", "ma_cross_down"):
            closes = tech["series"]["close"]
            s, l = technicals.sma(closes, 20), technicals.sma(closes, 50)
            pairs = [(a, b) for a, b in zip(s, l) if a is not None and b is not None]
            if len(pairs) >= 2:
                (ps, pl), (cs, cl) = pairs[-2], pairs[-1]
                value = round(cs - cl, 2)
                hit = (ps <= pl and cs > cl) if kind == "ma_cross_up" else \
                      (ps >= pl and cs < cl)
        if hit:
            with db.get_connection(path) as conn:
                conn.execute("UPDATE alerts SET last_triggered_at=?,last_value=? WHERE id=?",
                             (_now(), value, alert["id"]))
            triggered.append({**alert, "value": value, "provider": chart["provider"],
                              "message": f"{alert['stock_ticker']} {kind} "
                                         f"(value {value}, threshold {thr})"})
    return triggered


# ── Manual portfolio analysis (no demat) ────────────────────────────────────
def portfolio_add(symbol, quantity, buy_price, buy_date="", path=None, user_id=0):
    db.init_db(path)
    with db.get_connection(path) as conn:
        cur = conn.execute("""INSERT INTO portfolio (stock_ticker,quantity,buy_price,
          buy_date,added_date,user_id) VALUES (?,?,?,?,?,?)""",
          (symbol.upper(), float(quantity), float(buy_price), buy_date, _now(), user_id))
        return cur.lastrowid


def portfolio_remove(holding_id, path=None, user_id=0):
    db.init_db(path)
    with db.get_connection(path) as conn:
        conn.execute("DELETE FROM portfolio WHERE id=? AND user_id=?", (holding_id, user_id))


def portfolio_analysis(universe=None, path=None, provider=None, user_id=0) -> dict:
    db.init_db(path)
    universe = universe or default_universe()
    with db.get_connection(path) as conn:
        holdings = [dict(r) for r in conn.execute("SELECT * FROM portfolio WHERE user_id=? ORDER BY id", (user_id,))]
    rows, invested, current = [], 0.0, 0.0
    sector_value, sentiment_weighted, priced_value = {}, 0.0, 0.0
    for h in holdings:
        sec = universe.get(h["stock_ticker"])
        chart = get_chart_data(h["stock_ticker"], "1M", provider=provider)
        tech = technicals.analyse(chart["candles"])
        summ = db.get_summary_or_default(h["stock_ticker"], path)
        price = tech.get("last_close")
        inv = h["quantity"] * h["buy_price"]
        val = h["quantity"] * price if price is not None else None
        invested += inv
        if val is not None:
            current += val
            priced_value += val
            sector = (sec.sector if sec and sec.sector else "Unclassified")
            sector_value[sector] = sector_value.get(sector, 0) + val
            if summ["has_news"]:
                sentiment_weighted += val * summ["sentiment_score"]
        rows.append({**h, "company": sec.company_name if sec else h["stock_ticker"],
                     "sector": sec.sector if sec and sec.sector else "Unclassified",
                     "last_close": price, "invested": round(inv, 2),
                     "current_value": round(val, 2) if val is not None else None,
                     "pnl": round(val - inv, 2) if val is not None else None,
                     "pnl_pct": round((val / inv - 1) * 100, 2) if val and inv else None,
                     "sentiment_score": summ["sentiment_score"] if summ["has_news"] else None,
                     "provider": chart["provider"]})
    for r in rows:
        r["weight_pct"] = (round(r["current_value"] / priced_value * 100, 1)
                           if r["current_value"] is not None and priced_value else None)
    return {"holdings": rows, "invested": round(invested, 2),
            "current_value": round(current, 2),
            "pnl": round(current - invested, 2),
            "pnl_pct": round((current / invested - 1) * 100, 2) if invested else None,
            "sector_exposure_pct": {k: round(v / priced_value * 100, 1)
                                    for k, v in sector_value.items()} if priced_value else {},
            "value_weighted_sentiment": (round(sentiment_weighted / priced_value, 1)
                                         if priced_value and sentiment_weighted else None),
            "note": "Manual holdings only — no demat linking. Prices from chart "
                    "provider (demo/delayed, labelled per holding)."}


# ── Events calendar + IPO pages ─────────────────────────────────────────────
def add_event(title, event_date, event_type="results", symbol="", source="",
              is_demo=0, path=None):
    db.init_db(path)
    with db.get_connection(path) as conn:
        cur = conn.execute("""INSERT INTO events (stock_ticker,event_type,title,
          event_date,source,is_demo) VALUES (?,?,?,?,?,?)""",
          (symbol.upper(), event_type, title, event_date, source, is_demo))
        return cur.lastrowid


def list_events(path=None, upcoming_only=False):
    db.init_db(path)
    q = "SELECT * FROM events"
    if upcoming_only:
        q += " WHERE event_date >= date('now')"
    with db.get_connection(path) as conn:
        return [dict(r) for r in conn.execute(q + " ORDER BY event_date")]


def add_ipo(company_name, symbol="", open_date="", close_date="", price_band="",
            lot_size=None, exchange="NSE", source="", is_demo=0, path=None):
    db.init_db(path)
    with db.get_connection(path) as conn:
        cur = conn.execute("""INSERT INTO ipos (company_name,symbol,open_date,close_date,
          price_band,lot_size,exchange,source,is_demo) VALUES (?,?,?,?,?,?,?,?,?)""",
          (company_name, symbol.upper(), open_date, close_date, price_band,
           lot_size, exchange, source, is_demo))
        return cur.lastrowid


def list_ipos(path=None):
    db.init_db(path)
    with db.get_connection(path) as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM ipos ORDER BY open_date DESC")]


def seed_demo_events_ipos(path=None):
    """Clearly-labelled demo rows so UI isn't empty before real data is wired.
    Dates are illustrative — never present as real upcoming events/IPOs."""
    if list_events(path) or list_ipos(path):
        return {"seeded": False}
    add_event("DEMO: Example quarterly results", "2027-01-15", "results",
              "RELIANCE", "demo-seed", is_demo=1, path=path)
    add_event("DEMO: Example board meeting", "2027-01-20", "board_meeting",
              "TCS", "demo-seed", is_demo=1, path=path)
    add_ipo("DEMO Example Ltd (illustrative only)", "DEMOEX", "2027-01-10",
            "2027-01-14", "₹100–₹110 (demo)", 100, "NSE", "demo-seed",
            is_demo=1, path=path)
    return {"seeded": True, "note": "Demo rows labelled is_demo=1."}


# ── PDF stock snapshot (stdlib writer; text escaped) ────────────────────────
# Day 3: plain-English lines only. No raw internal dicts, no "inputs={...}",
# dashes/rupee rendered as safe text (Helvetica latin-1 has no em dash or
# rupee sign -- they used to print as "?"), and lines wrapped by WORD at a
# width that fits the page so the right edge is never cut.
_PDF_REPLACEMENTS = {
    "—": "-", "–": "-", "₹": "Rs. ", "✓": "Yes", "⚠": "Caution",
    "·": "-", "…": "...", "“": '"', "”": '"', "‘": "'", "’": "'",
    "×": "x", "−": "-", "±": "+/-",
}


def _pdf_text(text) -> str:
    out = str(text)
    for src, dst in _PDF_REPLACEMENTS.items():
        out = out.replace(src, dst)
    return out.encode("latin-1", "replace").decode("latin-1")


def _pdf_escape(text) -> str:
    return _pdf_text(text).replace("\\", "\\\\") \
                          .replace("(", "\\(").replace(")", "\\)")


def _pdf_num(value, suffix=""):
    if value in (None, ""):
        return "not available"
    if isinstance(value, float):
        text = f"{value:,.2f}".rstrip("0").rstrip(".")
    else:
        text = str(value)
    return text + suffix


def _pdf_wrap(lines, width=82):
    """Word-wrap (never mid-word slicing) so nothing runs off the page.
    82 chars at 11pt Helvetica from x=48 stays inside the 595pt page."""
    import textwrap
    wrapped = []
    for line in lines:
        if not line:
            wrapped.append("")
            continue
        indent = "  " if line.startswith("  ") else ""
        wrapped.extend(textwrap.wrap(
            line.strip(), width=width, initial_indent=indent,
            subsequent_indent=indent + "  ",
            break_long_words=False, break_on_hyphens=False) or [""])
    return wrapped


def pdf_stock_snapshot(symbol, universe=None, path=None, provider=None) -> bytes:
    page = analysis.stock_page(symbol, universe, path, provider=provider)
    if not page["available"]:
        lines = [f"StockSense snapshot: {symbol}", page["reason"]]
    else:
        sec, tech, agg = page["security"], page["technical"], page["news"]["aggregate"]
        returns = tech.get("returns_pct") or {}
        ret_text = ", ".join(
            f"{k.upper()} {_pdf_num(v, '%')}" for k, v in returns.items()
            if v is not None) or "not available"
        lines = [
            f"StockSense snapshot - {sec['company_name']} ({sec['symbol']})",
            f"Exchange: {sec['exchange']}   Sector: "
            f"{sec['sector'] or 'Unclassified'}",
            f"ISIN: {sec['isin'] or 'not available'}",
            f"Data: {page['chart']['delay_label']} "
            f"(provider: {page['chart']['provider']})",
            "",
            f"Last close: Rs. {_pdf_num(tech.get('last_close'))}   "
            f"Change: {_pdf_num(tech.get('change_pct'), '%')}",
            f"RSI (14): {_pdf_num(tech.get('rsi_14'))}   "
            f"SMA 20: {_pdf_num(tech.get('sma_20'))}   "
            f"SMA 50: {_pdf_num(tech.get('sma_50'))}",
            f"Support: {_pdf_num(tech.get('support'))}   "
            f"Resistance: {_pdf_num(tech.get('resistance'))}",
            f"Returns: {ret_text}",
            "",
            f"News tone: {agg['conclusion']}   "
            f"Score: {_pdf_num(agg['score'])}/100   "
            f"Articles: {agg['article_count']}   "
            f"Confidence: {agg['confidence']:.0%}",
            agg["explanation"],
            "",
            "Scores (0-100, formulas shown in the app):",
        ]
        for name, card in page["scorecards"].items():
            label = name.replace("_", " ").title()
            score = ("no evidence yet" if card["score"] is None
                     else f"{_pdf_num(card['score'])}/100")
            lines.append(f"  {label}: {score}")
            if card.get("formula"):
                lines.append(f"    How: {card['formula']}")
        lines += ["", "Risk checklist:"]
        for c in page["risk"]:
            status = {"ok": "OK", "caution": "Caution",
                      "unknown": "Unknown"}.get(c["status"], c["status"])
            lines.append(f"  [{status}] {c['check']}: {c['detail']}")
        lines += ["", "Evidence headlines:"]
        for e in page["news"]["evidence"][:8]:
            when = str(e.get("pub_date") or "undated")[:10]
            lines.append(f"  ({e['label']}, {_pdf_num(e['score'])}/100) "
                         f"{e['headline']} "
                         f"[{e.get('source') or 'unknown source'}, {when}]")
        if not page["news"]["evidence"]:
            lines.append("  No matched headlines yet.")
        lines += ["", "Analysis only - not investment advice, "
                      "not a trading platform."]
    wrapped = _pdf_wrap([_pdf_text(line) for line in lines])
    stream = ["BT /F1 11 Tf 48 800 Td 14 TL"]
    for line in wrapped[:52]:
        stream.append(f"({_pdf_escape(line)}) Tj T*")
    stream.append("ET")
    content = "\n".join(stream).encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF").encode()
    return bytes(out)
