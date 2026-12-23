"""Evidence-based headline sentiment (Phase 2).

Transparent lexicon scorer: every score can be explained by the exact terms
that fired. This is *news tone*, not a prediction and not investment advice.
Wording is deliberately softened: "Positive news tone", never "Profitable".
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone

# Finance-leaning lexicon, weight -2..+2. Kept small and auditable on purpose.
LEXICON = {
    # positive
    "profit": 1.2, "profits": 1.2, "growth": 1.0, "grows": 1.0, "grew": 1.0,
    "surge": 1.6, "surges": 1.6, "surged": 1.6, "rally": 1.4, "rallies": 1.4,
    "jump": 1.3, "jumps": 1.3, "jumped": 1.3, "beat": 1.2, "beats": 1.2,
    "record": 1.0, "strong": 0.9, "upgrade": 1.4, "upgraded": 1.4,
    "dividend": 0.8, "buyback": 1.0, "expansion": 0.8, "order": 0.5,
    "wins": 1.0, "win": 0.9, "approval": 0.9, "approved": 0.9, "launch": 0.5,
    "launches": 0.5, "gain": 1.0, "gains": 1.0, "rise": 1.0, "rises": 1.0,
    "rose": 1.0, "higher": 0.6, "boost": 1.0, "outperform": 1.3,
    "recovery": 0.9, "partnership": 0.6, "acquisition": 0.4, "deal": 0.4,
    # negative
    "loss": -1.2, "losses": -1.2, "fall": -1.0, "falls": -1.0, "fell": -1.0,
    "drop": -1.1, "drops": -1.1, "dropped": -1.1, "plunge": -1.7,
    "plunges": -1.7, "crash": -1.8, "decline": -1.0, "declines": -1.0,
    "downgrade": -1.4, "downgraded": -1.4, "fraud": -2.0, "scam": -1.8,
    "probe": -1.1, "penalty": -1.1, "fine": -0.9, "default": -1.6,
    "debt": -0.5, "weak": -0.9, "miss": -1.0, "misses": -1.0, "missed": -1.0,
    "cut": -0.8, "cuts": -0.8, "layoff": -1.0, "layoffs": -1.0,
    "resign": -0.8, "resigns": -0.8, "lawsuit": -1.1, "ban": -1.2,
    "warning": -0.9, "risk": -0.5, "slowdown": -1.0, "slump": -1.3,
    "lower": -0.6, "delay": -0.7, "delays": -0.7, "recall": -1.0,
    "stake sale": -0.4, "pledge": -0.6,
}
_NEGATORS = {"no", "not", "never", "without", "denies", "denied"}
_INTENSIFIERS = {"sharp": 1.4, "sharply": 1.4, "big": 1.3, "massive": 1.5,
                 "steep": 1.4, "strong": 1.2, "huge": 1.4}


def score_headline(headline: str) -> dict:
    """Return label, 0-100 score and the terms that explain it."""
    tokens = re.findall(r"[a-z']+", (headline or "").lower())
    hits, total = [], 0.0
    for i, tok in enumerate(tokens):
        weight = LEXICON.get(tok)
        if weight is None and i + 1 < len(tokens):
            weight = LEXICON.get(f"{tok} {tokens[i+1]}")
            if weight is not None:
                tok = f"{tok} {tokens[i+1]}"
        if weight is None:
            continue
        window = tokens[max(0, i - 3):i]
        if any(w in _NEGATORS for w in window):
            weight = -weight * 0.8
            hits.append({"term": tok, "weight": round(weight, 2), "negated": True})
        else:
            mult = next((_INTENSIFIERS[w] for w in window if w in _INTENSIFIERS), 1.0)
            weight = weight * mult
            hits.append({"term": tok, "weight": round(weight, 2), "negated": False})
        total += weight
    # Squash to 0..100 around neutral 50.
    score = round(50 + 50 * math.tanh(total / 2.5), 1)
    label = "Positive" if score >= 58 else "Negative" if score <= 42 else "Neutral"
    return {"label": label, "score": score, "raw": round(total, 2), "terms": hits,
            "explanation": ("No sentiment terms found — neutral by default."
                            if not hits else
                            ", ".join(f"{h['term']} ({h['weight']:+.1f})" for h in hits))}


def _age_days(pub_date, now=None) -> float:
    try:
        dt = datetime.fromisoformat(str(pub_date).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return 7.0  # undated: treated as a week old, never as "now"
    now = now or datetime.now(timezone.utc)
    return max(0.0, (now - dt).total_seconds() / 86400)


def aggregate_evidence(articles: list[dict], now=None) -> dict:
    """Aggregate matched articles into an explainable summary.

    articles: dicts with score/label/pub_date/source/match_confidence/relevance.
    Weight = recency decay x match confidence x relevance. Confidence reflects
    article count, source diversity and average match confidence — a single
    headline can never produce high confidence.
    """
    if not articles:
        return {"score": 50.0, "conclusion": "No news evidence yet",
                "positive_count": 0, "negative_count": 0, "neutral_count": 0,
                "article_count": 0, "confidence": 0.0, "confidence_label": "none",
                "has_news": False,
                "explanation": "No matched headlines in the current window. "
                               "Score 50 means 'no evidence', not neutral coverage."}
    pos = sum(1 for a in articles if a.get("label") == "Positive")
    neg = sum(1 for a in articles if a.get("label") == "Negative")
    neu = len(articles) - pos - neg
    wsum = wscore = 0.0
    for a in articles:
        w = (0.5 ** (_age_days(a.get("pub_date"), now) / 5.0)
             * float(a.get("match_confidence") or 0.8)
             * (0.5 + 0.5 * float(a.get("relevance") or 0.7)))
        wsum += w
        wscore += w * float(a.get("score") or 50)
    score = round(wscore / wsum, 1) if wsum else 50.0
    sources = {str(a.get("source") or "unknown") for a in articles}
    avg_conf = sum(float(a.get("match_confidence") or 0.8) for a in articles) / len(articles)
    confidence = round(min(0.95, (1 - math.exp(-len(articles) / 6.0)) * 0.6
                           + min(len(sources), 4) / 4 * 0.2 + avg_conf * 0.2), 3)
    if len(articles) == 1:
        confidence = min(confidence, 0.35)
    concl = ("Positive news tone" if score >= 58 else
             "Negative news tone" if score <= 42 else "Mixed / neutral news tone")
    return {"score": score, "conclusion": concl, "positive_count": pos,
            "negative_count": neg, "neutral_count": neu,
            "article_count": len(articles), "confidence": confidence,
            "confidence_label": ("high" if confidence >= 0.7 else
                                 "medium" if confidence >= 0.45 else "low"),
            "source_count": len(sources), "has_news": True,
            "explanation": (f"{len(articles)} matched headline(s) from {len(sources)} "
                            f"source(s): {pos} positive, {neg} negative, {neu} neutral. "
                            f"Recency/confidence-weighted tone {score}/100. "
                            "News tone only — not a price prediction.")}


def detect_spike(today_count: int, history_counts: list[int],
                 threshold: int = 3) -> dict:
    """Spike = today's matched-article count far above its own baseline."""
    baseline = (sum(history_counts) / len(history_counts)) if history_counts else 0.0
    is_spike = today_count >= threshold and today_count >= max(2.0, 2.5 * baseline)
    return {"is_spike": bool(is_spike), "today_count": today_count,
            "baseline_daily": round(baseline, 2),
            "explanation": (f"{today_count} matched headline(s) today vs "
                            f"{baseline:.1f}/day baseline.")}
