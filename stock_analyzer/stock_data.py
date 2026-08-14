"""
stock_data.py — All price data, technicals, metals, crypto, global markets
"""
import yfinance as yf
import pandas as pd
from config import INDEX_TICKER, SENSEX_TICKER, METALS_CRYPTO

GLOBAL_INDICES = {
    "S&P 500 (US)":  "^GSPC",
    "Dow Jones (US)": "^DJI",
    "Nasdaq (US)":   "^IXIC",
    "FTSE 100 (UK)": "^FTSE",
    "Nikkei 225 (JP)":"^N225",
    "USD/INR":       "USDINR=X",
}

SECTORS = {
    "💻 IT":       ["TCS","INFY","WIPRO","HCLTECH","TECHM","LTIM"],
    "🏦 Banking":  ["HDFCBANK","ICICIBANK","SBIN","KOTAKBANK","AXISBANK","INDUSINDBK"],
    "🚗 Auto":     ["MARUTI","TATAMOTORS","M&M","EICHERMOT","BAJAJ-AUTO","HEROMOTOCO"],
    "💊 Pharma":   ["SUNPHARMA","CIPLA","DRREDDY","DIVISLAB","APOLLOHOSP"],
    "⚡ Energy":   ["RELIANCE","ONGC","BPCL","NTPC","POWERGRID","COALINDIA"],
    "🏗️ Metals":  ["TATASTEEL","JSWSTEEL","HINDALCO"],
    "🛒 FMCG":    ["ITC","HINDUNILVR","BRITANNIA","NESTLEIND","TATACONSUM"],
}

def _safe(t):
    if t.startswith("^") or "=" in t or (t.endswith("-USD") or t.endswith("=F")):
        return t
    return f"{t}.NS"

def get_stock_history(ticker, period="1mo"):
    try: return yf.Ticker(_safe(ticker)).history(period=period)
    except: return pd.DataFrame()

def get_latest_price(ticker):
    try:
        h = get_stock_history(ticker, "5d").dropna(subset=["Close"])
        if h.empty: return None, None
        price = round(float(h["Close"].iloc[-1]), 2)
        change = 0.0
        if len(h) >= 2:
            prev = float(h["Close"].iloc[-2])
            if prev: change = round(((price - prev) / prev) * 100, 2)
        import math
        return (None, None) if math.isnan(price) else (price, change)
    except: return None, None

def get_52_week(ticker):
    try:
        h = get_stock_history(ticker, "1y").dropna(subset=["Close"])
        if h.empty: return None, None, None
        return round(float(h["Close"].max()),2), round(float(h["Close"].min()),2), round(float(h["Close"].iloc[-1]),2)
    except: return None, None, None

def get_intraday(ticker):
    try: return yf.Ticker(_safe(ticker)).history(period="1d", interval="5m")
    except: return pd.DataFrame()

def get_financial_ratios(ticker):
    try:
        info = yf.Ticker(_safe(ticker)).info
        def fmt(key, prefix="", suffix="", div=1, decimals=2):
            v = info.get(key)
            if v is None: return "N/A"
            return f"{prefix}{v/div:.{decimals}f}{suffix}"
        mc = info.get("marketCap"); rv = info.get("totalRevenue")
        dy = info.get("dividendYield")
        return {
            "Market Cap":     f"₹{mc/1e9:.1f}B" if mc else "N/A",
            "P/E Ratio":      fmt("trailingPE"),
            "EPS":            f"₹{info.get('trailingEps',0):.2f}" if info.get('trailingEps') else "N/A",
            "Dividend Yield": f"{dy*100:.2f}%" if dy else "N/A",
            "Beta":           fmt("beta"),
            "Book Value":     f"₹{info.get('bookValue',0):.2f}" if info.get('bookValue') else "N/A",
            "Revenue":        f"₹{rv/1e9:.1f}B" if rv else "N/A",
            "52W High":       f"₹{info.get('fiftyTwoWeekHigh',0):,.2f}" if info.get('fiftyTwoWeekHigh') else "N/A",
            "52W Low":        f"₹{info.get('fiftyTwoWeekLow',0):,.2f}" if info.get('fiftyTwoWeekLow') else "N/A",
            "Avg Volume":     f"{info.get('averageVolume',0):,}" if info.get('averageVolume') else "N/A",
        }
    except: return {}

def get_technicals(ticker, period="3mo"):
    hist = get_stock_history(ticker, period)
    if hist.empty or len(hist) < 30: return hist
    try:
        import pandas_ta as ta
        h = hist.copy()
        h['RSI'] = ta.rsi(h['Close'], length=14)
        macd = ta.macd(h['Close'], fast=12, slow=26, signal=9)
        if macd is not None and not macd.empty:
            h['MACD'] = macd.iloc[:, 0]; h['MACD_Signal'] = macd.iloc[:, 2]
        bb = ta.bbands(h['Close'], length=20, std=2.0)
        if bb is not None and not bb.empty:
            h['BB_Lower'] = bb.iloc[:, 0]; h['BB_Mid'] = bb.iloc[:, 1]; h['BB_Upper'] = bb.iloc[:, 2]
        return h
    except: return hist

def detect_divergence(ticker, sentiment_score):
    price, change = get_latest_price(ticker)
    if price is None or change is None: return None, None
    if sentiment_score > 65 and change < -1.5:
        return "🟢 BULLISH DIVERGENCE", f"Good news ({sentiment_score}/100) but price fell {change:.1f}% — possible buy opportunity"
    if sentiment_score < 35 and change > 1.5:
        return "🔴 BEARISH DIVERGENCE", f"Bad news ({sentiment_score}/100) but price rose {change:.1f}% — possible trap"
    return None, None

def get_stock_health_score(sentiment_score, ticker):
    price, change = get_latest_price(ticker)
    hist = get_technicals(ticker, "1mo")
    rsi_score = 50
    if 'RSI' in hist.columns:
        rsi_series = hist['RSI'].dropna()
        if not rsi_series.empty:
            rsi = float(rsi_series.iloc[-1])
            if rsi < 30: rsi_score = 75
            elif rsi > 70: rsi_score = 25
            else: rsi_score = 50
    price_score = 50
    if change is not None:
        price_score = min(100, max(0, 50 + change * 4))
    health = (sentiment_score * 0.5) + (rsi_score * 0.3) + (price_score * 0.2)
    return int(min(100, max(0, health)))

def simple_backtest(ticker, period="1y", short_win=20, long_win=50):
    hist = get_stock_history(ticker, period).dropna()
    if hist.empty or len(hist) < long_win + 10: return None, None, None
    h = hist.copy()
    h['SMA_S'] = h['Close'].rolling(short_win).mean()
    h['SMA_L'] = h['Close'].rolling(long_win).mean()
    h = h.dropna()
    h['Signal'] = (h['SMA_S'] > h['SMA_L']).astype(int)
    h['Return'] = h['Close'].pct_change()
    h['Strategy'] = h['Signal'].shift(1) * h['Return']
    strat = round(((h['Strategy'] + 1).prod() - 1) * 100, 2)
    bhold = round(((h['Close'].iloc[-1] / h['Close'].iloc[0]) - 1) * 100, 2)
    return h, strat, bhold

def get_ticker_prices(tickers):
    result = {}
    for t in tickers:
        price, change = get_latest_price(t)
        if price: result[t] = (price, change)
    return result

def get_market_summary():
    result = {}
    for name, tkr in [("Nifty 50", INDEX_TICKER), ("Sensex", SENSEX_TICKER)]:
        try:
            data = yf.Ticker(tkr).history(period="5d")
            if not data.empty:
                latest = round(float(data["Close"].iloc[-1]), 2)
                change = 0.0
                if len(data) >= 2:
                    prev = float(data["Close"].iloc[-2])
                    if prev: change = round(((latest - prev) / prev) * 100, 2)
                result[name] = {"price": latest, "change": change}
            else: result[name] = {"price": None, "change": 0.0}
        except: result[name] = {"price": None, "change": 0.0}
    return result

def get_nifty_history(period="1mo"):
    try: return yf.Ticker(INDEX_TICKER).history(period=period)
    except: return pd.DataFrame()

def get_event_impact(event_date_str, window_days=10):
    try:
        event_date = pd.to_datetime(event_date_str)
        data = yf.Ticker(INDEX_TICKER).history(
            start=event_date - pd.Timedelta(days=window_days),
            end=event_date + pd.Timedelta(days=window_days))
        if data.empty or len(data) < 2: return data, None, event_date
        pct = round(((float(data["Close"].iloc[-1]) - float(data["Close"].iloc[0])) / float(data["Close"].iloc[0])) * 100, 2)
        return data, pct, event_date
    except: return pd.DataFrame(), None, pd.Timestamp(event_date_str)

def get_custom_range(start, end):
    try: return yf.Ticker(INDEX_TICKER).history(start=str(start), end=str(end))
    except: return pd.DataFrame()

def event_conclusion(name, pct):
    if pct is None: return f"Not enough data for {name}."
    return f"{name} caused a {abs(pct):.1f}% {'rise' if pct>0 else 'decline'} in Nifty 50."

def get_metals_crypto():
    result = {}
    for name, tkr in METALS_CRYPTO.items():
        try:
            data = yf.Ticker(tkr).history(period="5d")
            if not data.empty:
                d = data["Close"].dropna()
                price = round(float(d.iloc[-1]), 2)
                change = round(((float(d.iloc[-1]) - float(d.iloc[-2])) / float(d.iloc[-2])) * 100, 2) if len(d) >= 2 else 0.0
                result[name] = {"price": price, "change": change}
        except: result[name] = {"price": None, "change": 0.0}
    return result

def get_global_markets():
    result = {}
    for name, tkr in GLOBAL_INDICES.items():
        try:
            data = yf.Ticker(tkr).history(period="5d")
            if not data.empty:
                d = data["Close"].dropna()
                price = round(float(d.iloc[-1]), 2)
                change = round(((float(d.iloc[-1]) - float(d.iloc[-2])) / float(d.iloc[-2])) * 100, 2) if len(d) >= 2 else 0.0
                result[name] = {"price": price, "change": change}
        except: result[name] = {"price": None, "change": 0.0}
    return result

def get_sector_analysis(summaries):
    sd = {r[0]: r[4] or 50 for r in summaries}
    return {sector: round(sum(sd.get(t,50) for t in tickers)/len(tickers),1)
            for sector, tickers in SECTORS.items()}