"""Chart data + market hours. Provider abstraction; demo/offline by default.

Honesty rule: Yahoo/yfinance data is delayed and not licensed for public
redistribution. It is a college-prototype provider only. Every payload carries
provider, delay label and generated-at timestamp. No network in tests.
"""
from __future__ import annotations
import hashlib, math, os, time as _time
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
MARKET_OPEN, MARKET_CLOSE = time(9, 15), time(15, 30)

# timeframe -> (provider period, interval, demo bars, bar minutes)
TIMEFRAMES = {
    "1D": ("1d", "5m", 75, 5), "5D": ("5d", "15m", 125, 15),
    "1M": ("1mo", "1d", 22, 1440), "3M": ("3mo", "1d", 66, 1440),
    "6M": ("6mo", "1d", 132, 1440), "1Y": ("1y", "1d", 252, 1440),
    "5Y": ("5y", "1wk", 260, 10080),
}

def ist_now() -> datetime:
    return datetime.now(IST)

def is_market_open(at: datetime | None = None) -> bool:
    """NSE equity hours Mon-Fri 09:15-15:30 IST, excluding imported holidays
    (data/market_holidays.csv; weekends-only until that file is added)."""
    at = (at or ist_now()).astimezone(IST)
    if at.weekday() >= 5 or not (MARKET_OPEN <= at.time() < MARKET_CLOSE):
        return False
    from .market_calendar import holiday_on
    return holiday_on(at.date()) is None

class DemoProvider:
    """Deterministic synthetic OHLCV for offline demo/tests. Clearly labelled."""
    name, delay_label = "demo", "Demo data — not real prices"
    def candles(self, symbol: str, timeframe: str) -> list[dict]:
        _, _, bars, minutes = TIMEFRAMES[timeframe]
        seed = int(hashlib.sha256(symbol.upper().encode()).hexdigest()[:8], 16)
        price = 100 + seed % 3000
        end = ist_now().replace(second=0, microsecond=0)
        out = []
        for i in range(bars):
            wave = math.sin((i + seed % 17) / 6.0) * 0.012 + ((seed >> (i % 13)) & 7 - 3) * 0.0015
            open_ = price; close = max(1.0, price * (1 + wave))
            high, low = max(open_, close) * 1.004, min(open_, close) * 0.996
            ts = end - timedelta(minutes=minutes * (bars - 1 - i))
            out.append({"time": ts.isoformat(), "open": round(open_, 2), "high": round(high, 2),
                        "low": round(low, 2), "close": round(close, 2),
                        "volume": int(10000 + ((seed + i * 7919) % 900000))})
            price = close
        return out

# Yahoo symbol mapping: NSE equities get .NS; indices keep caret symbols.
INDEX_SYMBOLS = {"^NSEI": "^NSEI", "^NSEBANK": "^NSEBANK", "^BSESN": "^BSESN",
                 "NIFTY50": "^NSEI", "NIFTYBANK": "^NSEBANK", "SENSEX": "^BSESN"}

def yahoo_symbol(symbol: str) -> str:
    sym = symbol.upper().strip()
    if sym in INDEX_SYMBOLS:
        return INDEX_SYMBOLS[sym]
    if sym.startswith("^") or sym.endswith((".NS", ".BO")):
        return sym
    return f"{sym}.NS"

class YFinanceProvider:
    """Optional delayed prototype provider (Yahoo Finance via yfinance).

    Lazy import, in-memory TTL cache, request timeout, injectable ticker
    factory for offline tests. Delayed data, not real-time, and not licensed
    for public redistribution — college prototype use only.
    """
    name, delay_label = "yfinance", "Delayed data via Yahoo Finance — not real-time"
    data_kind = "delayed"

    def __init__(self, timeout=10, cache_ttl=300, ticker_factory=None, clock=None):
        self.timeout, self.cache_ttl = timeout, cache_ttl
        self._ticker_factory = ticker_factory
        self._clock = clock or _time.monotonic
        self._cache: dict = {}

    def _ticker(self, yahoo_sym):
        if self._ticker_factory is not None:
            return self._ticker_factory(yahoo_sym)
        import yfinance as yf  # optional dependency
        return yf.Ticker(yahoo_sym)

    def candles(self, symbol: str, timeframe: str) -> list[dict]:
        period, interval, _, _ = TIMEFRAMES[timeframe]
        yahoo_sym = yahoo_symbol(symbol)
        key = (yahoo_sym, timeframe)
        hit = self._cache.get(key)
        if hit and self._clock() - hit[0] < self.cache_ttl:
            return [dict(c) for c in hit[1]]
        ticker = self._ticker(yahoo_sym)
        try:
            hist = ticker.history(period=period, interval=interval,
                                  timeout=self.timeout)
        except TypeError:  # older yfinance without timeout kwarg
            hist = ticker.history(period=period, interval=interval)
        if hist is None or getattr(hist, "empty", True):
            raise ValueError(f"No delayed chart data returned for {symbol} ({yahoo_sym})")
        out = []
        for ts, row in hist.iterrows():
            def _f(col):
                v = row.get(col) if hasattr(row, "get") else row[col]
                return float(v)
            try:
                close = _f("Close")
            except Exception:
                continue
            if close != close:  # NaN guard without importing pandas/numpy
                continue
            if hasattr(ts, "tz_convert"):
                stamp = ts.tz_convert(IST).isoformat()
            elif getattr(ts, "tzinfo", None):
                stamp = ts.astimezone(IST).isoformat()
            else:
                stamp = ts.isoformat()
            out.append({"time": stamp,
                        "open": _f("Open"), "high": _f("High"),
                        "low": _f("Low"), "close": close,
                        "volume": int(row.get("Volume") or 0) if hasattr(row, "get") else 0})
        if not out:
            raise ValueError(f"No usable delayed candles for {symbol} ({yahoo_sym})")
        self._cache[key] = (self._clock(), [dict(c) for c in out])
        return out

DemoProvider.data_kind = "demo"
_PROVIDER_CACHE: dict = {}

def provider_from_name(name: str | None):
    """Shared provider instance by name ('demo' | 'yfinance')."""
    key = (name or "demo").lower()
    if key not in ("demo", "yfinance"):
        raise ValueError(f"Unknown provider {name!r}; use 'demo' or 'yfinance'")
    if key not in _PROVIDER_CACHE:
        _PROVIDER_CACHE[key] = YFinanceProvider() if key == "yfinance" else DemoProvider()
    return _PROVIDER_CACHE[key]

def selected_provider_name() -> str:
    name = os.environ.get("STOCKSENSE_PROVIDER", "demo").lower()
    return name if name in ("demo", "yfinance") else "demo"

def _default_provider():
    return provider_from_name(selected_provider_name())

def get_chart_data(symbol: str, timeframe: str = "1M", provider=None,
                   allow_demo_fallback: bool = True) -> dict:
    tf = timeframe.upper()
    if tf not in TIMEFRAMES:
        raise ValueError(f"Unsupported timeframe {timeframe!r}; use one of {sorted(TIMEFRAMES)}")
    provider = provider or _default_provider()
    requested, fallback_reason = provider.name, ""
    try:
        candles, used, fallback = provider.candles(symbol, tf), provider, False
        if not candles:
            raise ValueError("provider returned no candles")
    except Exception as exc:
        if not allow_demo_fallback or isinstance(provider, DemoProvider):
            raise
        used = provider_from_name("demo")
        candles, fallback = used.candles(symbol, tf), True
        fallback_reason = f"{requested} unavailable ({exc}); showing demo prices instead."
    period, interval, _, _ = TIMEFRAMES[tf]
    return {"symbol": symbol.upper(), "timeframe": tf, "period": period, "interval": interval,
            "provider": used.name, "requested_provider": requested,
            "data_kind": getattr(used, "data_kind", "demo"),
            "delay_label": used.delay_label, "is_demo": used.name == "demo",
            "fallback_used": fallback, "fallback_reason": fallback_reason,
            "market_open": is_market_open(),
            "as_of": candles[-1]["time"] if candles else None,
            "generated_at": ist_now().isoformat(), "candles": candles}
