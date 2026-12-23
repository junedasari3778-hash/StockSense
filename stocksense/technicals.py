"""Technical analysis from OHLCV candles (Phase 2). Pure stdlib, descriptive
only — indicators describe the chart, they are not buy/sell signals."""
from __future__ import annotations

import math
import statistics


def sma(values, period):
    out = [None] * len(values)
    for i in range(period - 1, len(values)):
        out[i] = sum(values[i - period + 1:i + 1]) / period
    return out


def ema(values, period):
    if not values:
        return []
    k = 2 / (period + 1)
    out, prev = [], values[0]
    for i, v in enumerate(values):
        prev = v if i == 0 else v * k + prev * (1 - k)
        out.append(prev if i >= period - 1 else None)
    return out


def rsi(closes, period=14):
    """Wilder's RSI. None until enough data."""
    out = [None] * len(closes)
    if len(closes) <= period:
        return out
    gains = [max(closes[i] - closes[i - 1], 0) for i in range(1, period + 1)]
    losses = [max(closes[i - 1] - closes[i], 0) for i in range(1, period + 1)]
    avg_g, avg_l = sum(gains) / period, sum(losses) / period
    for i in range(period, len(closes)):
        if i > period:
            d = closes[i] - closes[i - 1]
            avg_g = (avg_g * (period - 1) + max(d, 0)) / period
            avg_l = (avg_l * (period - 1) + max(-d, 0)) / period
        out[i] = 100.0 if avg_l == 0 else round(100 - 100 / (1 + avg_g / avg_l), 2)
    return out


def macd(closes, fast=12, slow=26, signal=9):
    ef, es = ema(closes, fast), ema(closes, slow)
    line = [None if a is None or b is None else a - b for a, b in zip(ef, es)]
    vals = [v for v in line if v is not None]
    sig_vals = ema(vals, signal) if vals else []
    sig, hist, j = [None] * len(closes), [None] * len(closes), 0
    for i, v in enumerate(line):
        if v is not None:
            sig[i] = sig_vals[j]
            hist[i] = None if sig[i] is None else v - sig[i]
            j += 1
    return {"macd": line, "signal": sig, "histogram": hist}


def bollinger(closes, period=20, mult=2.0):
    mid = sma(closes, period)
    upper, lower = [None] * len(closes), [None] * len(closes)
    for i in range(period - 1, len(closes)):
        sd = statistics.pstdev(closes[i - period + 1:i + 1])
        upper[i], lower[i] = mid[i] + mult * sd, mid[i] - mult * sd
    return {"middle": mid, "upper": upper, "lower": lower}


def _last(series):
    for v in reversed(series):
        if v is not None:
            return round(v, 2)
    return None


def analyse(candles: list[dict]) -> dict:
    """Full technical snapshot for one stock's candles."""
    if not candles:
        return {"available": False, "reason": "No candle data."}
    closes = [float(c["close"]) for c in candles]
    highs = [float(c["high"]) for c in candles]
    lows = [float(c["low"]) for c in candles]
    vols = [float(c.get("volume") or 0) for c in candles]
    last = closes[-1]
    m = macd(closes)
    bb = bollinger(closes)
    sma20, sma50 = _last(sma(closes, 20)), _last(sma(closes, 50))
    ema20 = _last(ema(closes, 20))
    rsi_v = _last(rsi(closes))
    hi, lo = max(highs), min(lows)
    pos52 = round((last - lo) / (hi - lo) * 100, 1) if hi > lo else None

    def ret(n):
        return round((last / closes[-n - 1] - 1) * 100, 2) if len(closes) > n else None

    daily = [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]
    vol = (round(statistics.pstdev(daily[-20:]) * math.sqrt(252) * 100, 1)
           if len(daily) >= 5 else None)
    # Support/resistance: recent swing extremes (descriptive levels).
    window = min(len(candles), 60)
    support = round(min(lows[-window:]), 2)
    resistance = round(max(highs[-window:]), 2)
    trend_bits = []
    if sma20 is not None:
        trend_bits.append(f"price {'above' if last >= sma20 else 'below'} 20-period SMA")
    if sma20 is not None and sma50 is not None:
        trend_bits.append(f"20-SMA {'above' if sma20 >= sma50 else 'below'} 50-SMA")
    if rsi_v is not None:
        trend_bits.append(f"RSI {rsi_v} ({'overbought zone' if rsi_v >= 70 else 'oversold zone' if rsi_v <= 30 else 'neutral zone'})")
    return {
        "available": True, "bars": len(candles), "last_close": round(last, 2),
        "change_pct": ret(1), "returns_pct": {"1w": ret(5), "1m": ret(21),
                                               "3m": ret(63), "6m": ret(126),
                                               "1y": ret(252)},
        "sma_20": sma20, "sma_50": sma50, "ema_20": ema20, "rsi_14": rsi_v,
        "macd": _last(m["macd"]), "macd_signal": _last(m["signal"]),
        "macd_histogram": _last(m["histogram"]),
        "bollinger": {"upper": _last(bb["upper"]), "middle": _last(bb["middle"]),
                      "lower": _last(bb["lower"])},
        "period_high": round(hi, 2), "period_low": round(lo, 2),
        "range_position_pct": pos52,   # position in loaded range (≈52w on 1Y)
        "support": support, "resistance": resistance,
        "avg_volume": int(sum(vols[-20:]) / max(1, len(vols[-20:]))),
        "annualised_volatility_pct": vol,
        "description": ("Descriptive only: " + "; ".join(trend_bits) + "."
                        if trend_bits else "Not enough bars for trend description."),
        "series": {"close": closes, "sma_20": sma(closes, 20),
                   "ema_20": ema(closes, 20), "rsi_14": rsi(closes),
                   "macd": m["macd"], "macd_signal": m["signal"]},
    }


def backtest_sma_crossover(candles, short=10, long=30, cost_pct=0.1) -> dict:
    """Long-only SMA crossover backtest with costs. Historical simulation,
    not a promise. Reports trades/drawdown so results can't be cherry-picked."""
    closes = [float(c["close"]) for c in candles]
    if short >= long:
        return {"available": False, "reason": "Short SMA must be below long SMA."}
    if len(closes) <= long + 2:
        return {"available": False, "reason": "Not enough bars for this backtest."}
    s, l = sma(closes, short), sma(closes, long)
    cash, shares, trades, equity = 100000.0, 0.0, 0, []
    for i in range(len(closes)):
        if s[i] is not None and l[i] is not None and i > 0 \
                and s[i - 1] is not None and l[i - 1] is not None:
            if s[i - 1] <= l[i - 1] and s[i] > l[i] and shares == 0:
                shares = cash * (1 - cost_pct / 100) / closes[i]
                cash, trades = 0.0, trades + 1
            elif s[i - 1] >= l[i - 1] and s[i] < l[i] and shares > 0:
                cash = shares * closes[i] * (1 - cost_pct / 100)
                shares, trades = 0.0, trades + 1
        equity.append(cash + shares * closes[i])
    final = equity[-1]
    peak, max_dd = equity[0], 0.0
    for e in equity:
        peak = max(peak, e)
        max_dd = min(max_dd, e / peak - 1)
    buy_hold = 100000 * closes[-1] / closes[long]
    return {"available": True, "strategy": f"SMA {short}/{long} crossover",
            "cost_pct_per_trade": cost_pct, "trades": trades,
            "final_value": round(final, 2),
            "return_pct": round((final / 100000 - 1) * 100, 2),
            "buy_and_hold_pct": round((buy_hold / 100000 - 1) * 100, 2),
            "max_drawdown_pct": round(max_dd * 100, 2),
            "note": "Historical simulation on loaded (possibly demo/delayed) data. "
                    "Past simulation ≠ future returns. Not advice."}
