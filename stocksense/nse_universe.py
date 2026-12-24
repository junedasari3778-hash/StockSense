"""NSE security master + headline entity matching.

Phase 1 goal: a credible foundation, not a substring keyword hack.
- Load an official-style NSE equity CSV when present in data/.
- Fall back to the 187 hand-tuned tickers/aliases from the original prototype.
- Match headlines with word boundaries, longest-alias-wins overlap suppression,
  ambiguity handling and a confidence/relevance score.
"""
from __future__ import annotations

import csv
import difflib
import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
FALLBACK_JSON = DATA_DIR / "fallback_universe.json"
CSV_CANDIDATES = ("nse_equity.csv", "EQUITY_L.csv", "nse_stocks.csv", "security_master.csv")

_SUFFIXES = {
    "limited", "ltd", "private", "pvt", "company", "co", "corporation", "corp",
    "india", "indian",  # only stripped from the *end* of a cleaned name
}
# Aliases that are ordinary English words / too ambiguous in lower case.
# They only match when written as an acronym (upper case) in the headline,
# or via a longer unambiguous alias.
RISKY_ALIASES = {
    "sail", "upl", "acc", "hul", "fss", "idea", "trent", "titan", "route",
    "solar", "power", "bank", "finance", "capital", "energy", "motors",
    # Short/common-word aliases added for search (Day 1): in headlines they
    # only count when written as acronyms (VI, BOB, RIL, HERO, ...).
    "vi", "bob", "boi", "ril", "hero", "rec", "oil", "nh", "lt",
}
# Hand fixes for well-known ambiguities. These supplement, never replace, CSV data.
# Day 1 (2026-12-24): expanded common-name search for popular Indian stocks --
# group short names (hdfc, icici, kotak), abbreviations (sbi, bob, pnb),
# consumer brands (zomato, dmart, zudio, tanishq), old names after renames
# (zomato -> Eternal, ltimindtree -> LTM, hdfc ltd -> HDFC Bank) and PSU
# short names. Group words that are genuinely ambiguous (tata, adani, bajaj)
# are deliberately NOT pinned to one company; ranking orders those instead.
HAND_ALIASES = {
    "ITC": ("itc", "itc limited", "itc ltd"),
    "SBIN": ("state bank of india", "state bank", "sbi"),
    "SBICARD": ("sbi cards and payment services", "sbi cards", "sbi card"),
    "SBILIFE": ("sbi life insurance", "sbi life"),
    "LICI": ("life insurance corporation of india", "life insurance corporation", "lic"),
    "LICHSGFIN": ("lic housing finance", "lic housing"),
    "HINDUNILVR": ("hindustan unilever", "hul"),
    "SAIL": ("steel authority of india", "sail"),
    "UPL": ("upl limited", "upl"),
    "NYKAA": ("nykaa", "f s n e commerce ventures", "fsn e commerce"),
    "RELIANCE": ("reliance industries", "ril"),
    "JIOFIN": ("jio financial services", "jio finance", "jio financial", "jio"),
    "HDFCBANK": ("hdfc bank", "hdfc", "hdfc limited", "hdfc ltd",
                 "housing development finance corporation"),
    "HDFCLIFE": ("hdfc life insurance", "hdfc life"),
    "HDFCAMC": ("hdfc asset management", "hdfc amc", "hdfc mutual fund"),
    "ICICIBANK": ("icici bank", "icici"),
    "ICICIGI": ("icici lombard general insurance", "icici lombard"),
    "ICICILIFE": ("icici prudential life insurance", "icici prudential life",
                  "icici life insurance", "icici life"),
    "KOTAKBANK": ("kotak mahindra bank", "kotak bank", "kotak"),
    "AXISBANK": ("axis bank", "axis"),
    "BANKBARODA": ("bank of baroda", "bob"),
    "PNB": ("punjab national bank", "punjab national", "pnb"),
    "PNBHOUSING": ("pnb housing finance", "pnb housing"),
    "CANBK": ("canara bank", "canara"),
    "UNIONBANK": ("union bank of india", "union bank"),
    "BANKINDIA": ("bank of india", "boi"),
    "MAHABANK": ("bank of maharashtra",),
    "CENTRALBK": ("central bank of india",),
    "IOB": ("indian overseas bank",),
    "UCOBANK": ("uco bank",),
    "INDUSINDBK": ("indusind bank", "indusind"),
    "FEDERALBNK": ("federal bank",),
    "IDFCFIRSTB": ("idfc first bank", "idfc bank", "idfc"),
    "YESBANK": ("yes bank",),
    "AUBANK": ("au small finance bank", "au small finance", "au bank"),
    "BANDHANBNK": ("bandhan bank", "bandhan"),
    "RBLBANK": ("rbl bank",),
    "INFY": ("infosys",),
    "TCS": ("tata consultancy services", "tata consultancy", "tcs"),
    "WIPRO": ("wipro",),
    "HCLTECH": ("hcl technologies", "hcltech", "hcl tech", "hcl"),
    "TECHM": ("tech mahindra",),
    "LTM": ("ltimindtree", "lti mindtree", "lt mindtree", "mindtree",
            "l and t infotech", "larsen and toubro infotech"),
    "PERSISTENT": ("persistent systems", "persistent"),
    "COFORGE": ("coforge", "niit technologies"),
    "MPHASIS": ("mphasis",),
    "OFSS": ("oracle financial services software", "oracle financial", "ofss"),
    "TATAELXSI": ("tata elxsi",),
    "LTTS": ("l and t technology services", "lt technology services",
             "l and t technology", "lt tech services"),
    "TMPV": ("tata motors", "tata motors passenger vehicles",
             "jaguar land rover", "jlr"),
    "TMCV": ("tata motors commercial vehicles", "tata motors cv"),
    "TATASTEEL": ("tata steel",),
    "TATAPOWER": ("tata power",),
    "TATACONSUM": ("tata consumer products", "tata consumer", "tata tea"),
    "TATACHEM": ("tata chemicals",),
    "LT": ("larsen and toubro", "larsen", "l and t"),
    "BHARTIARTL": ("bharti airtel", "airtel", "bharti"),
    "IDEA": ("vodafone idea", "vodafone", "vi telecom", "vi"),
    "ADANIENT": ("adani enterprises",),
    "ADANIPORTS": ("adani ports and special economic zone", "adani ports"),
    "ADANIPOWER": ("adani power",),
    "ADANIGREEN": ("adani green energy", "adani green"),
    "ADANIENSOL": ("adani energy solutions", "adani transmission"),
    "ATGL": ("adani total gas",),
    "BAJFINANCE": ("bajaj finance",),
    "BAJAJFINSV": ("bajaj finserv",),
    "BAJAJ-AUTO": ("bajaj auto",),
    "BAJAJHFL": ("bajaj housing finance", "bajaj housing"),
    "MARUTI": ("maruti suzuki india", "maruti suzuki", "maruti", "suzuki"),
    "M&M": ("mahindra and mahindra", "m and m", "mahindra"),
    "M&MFIN": ("mahindra and mahindra financial services",
               "mahindra finance", "mahindra financial"),
    "HEROMOTOCO": ("hero motocorp", "hero moto", "hero"),
    "EICHERMOT": ("eicher motors", "eicher", "royal enfield"),
    "TVSMOTOR": ("tvs motor company", "tvs motor", "tvs motors"),
    "ASHOKLEY": ("ashok leyland",),
    "MOTHERSON": ("samvardhana motherson", "motherson"),
    "ETERNAL": ("eternal", "zomato", "blinkit"),
    "SWIGGY": ("swiggy",),
    "PAYTM": ("paytm", "one97 communications", "one 97 communications"),
    "DMART": ("avenue supermarts", "d mart", "dmart"),
    "TRENT": ("trent", "zudio", "westside"),
    "TITAN": ("titan company", "titan", "tanishq"),
    "INDIGO": ("interglobe aviation", "interglobe", "indigo airlines", "indigo"),
    "IRCTC": ("indian railway catering and tourism", "irctc"),
    "HAL": ("hindustan aeronautics", "hal"),
    "BEL": ("bharat electronics", "bel"),
    "NTPC": ("ntpc",),
    "POWERGRID": ("power grid corporation of india", "power grid", "pgcil"),
    "ONGC": ("oil and natural gas corporation", "ongc"),
    "COALINDIA": ("coal india",),
    "IOC": ("indian oil corporation", "indian oil", "ioc"),
    "BPCL": ("bharat petroleum corporation", "bharat petroleum", "bpcl"),
    "HINDPETRO": ("hindustan petroleum corporation", "hindustan petroleum", "hpcl"),
    "GAIL": ("gail india", "gail"),
    "OIL": ("oil india",),
    "PFC": ("power finance corporation", "pfc"),
    "RECLTD": ("rec limited", "rural electrification corporation", "rec"),
    "IRFC": ("indian railway finance corporation", "irfc"),
    "RVNL": ("rail vikas nigam", "rvnl"),
    "NHPC": ("nhpc",),
    "VEDL": ("vedanta",),
    "JSWSTEEL": ("jsw steel", "jsw"),
    "HINDALCO": ("hindalco industries", "hindalco"),
    "NATIONALUM": ("national aluminium company", "national aluminium", "nalco"),
    "NMDC": ("nmdc",),
    "HINDCOPPER": ("hindustan copper",),
    "ULTRACEMCO": ("ultratech cement", "ultratech"),
    "GRASIM": ("grasim industries", "grasim"),
    "SHREECEM": ("shree cement",),
    "AMBUJACEM": ("ambuja cements", "ambuja cement", "ambuja"),
    "ACC": ("acc limited", "acc cement", "acc"),
    "ASIANPAINT": ("asian paints",),
    "BERGEPAINT": ("berger paints",),
    "PIDILITIND": ("pidilite industries", "pidilite", "fevicol"),
    "NESTLEIND": ("nestle india", "nestle"),
    "BRITANNIA": ("britannia industries", "britannia"),
    "MARICO": ("marico",),
    "DABUR": ("dabur india", "dabur"),
    "GODREJCP": ("godrej consumer products", "godrej consumer"),
    "COLPAL": ("colgate palmolive india", "colgate palmolive", "colgate"),
    "VBL": ("varun beverages", "pepsi bottler"),
    "UBL": ("united breweries", "kingfisher beer"),
    "JUBLFOOD": ("jubilant foodworks", "dominos india", "domino pizza india"),
    "BATAINDIA": ("bata india", "bata"),
    "PAGEIND": ("page industries", "jockey india"),
    "SUNPHARMA": ("sun pharmaceutical industries", "sun pharma", "sun pharmaceutical"),
    "CIPLA": ("cipla",),
    "DRREDDY": ("dr reddy laboratories", "dr reddy", "dr reddys"),
    "DIVISLAB": ("divi laboratories", "divis laboratories", "divis lab", "divis"),
    "TORNTPHARM": ("torrent pharmaceuticals", "torrent pharma"),
    "LUPIN": ("lupin",),
    "AUROPHARMA": ("aurobindo pharma", "aurobindo"),
    "ALKEM": ("alkem laboratories", "alkem"),
    "BIOCON": ("biocon",),
    "MANKIND": ("mankind pharma", "mankind"),
    "ZYDUSLIFE": ("zydus lifesciences", "zydus"),
    "APOLLOHOSP": ("apollo hospitals enterprise", "apollo hospitals", "apollo hospital"),
    "MAXHEALTH": ("max healthcare institute", "max healthcare", "max hospital"),
    "FORTIS": ("fortis healthcare", "fortis hospitals", "fortis"),
    "MEDANTA": ("global health", "medanta"),
    "NH": ("narayana hrudayalaya", "narayana health", "nh"),
    "LALPATHLAB": ("dr lal path labs", "lal path labs", "dr lal"),
    "SHRIRAMFIN": ("shriram finance", "shriram transport finance"),
    "CHOLAFIN": ("cholamandalam investment and finance", "cholamandalam finance",
                 "cholamandalam", "chola finance"),
    "MUTHOOTFIN": ("muthoot finance", "muthoot"),
    "MANAPPURAM": ("manappuram finance", "manappuram"),
    "ANGELONE": ("angel one", "angel broking"),
    "BSE": ("bse limited", "bombay stock exchange", "bse"),
    "MCX": ("multi commodity exchange of india", "multi commodity exchange", "mcx"),
    "CDSL": ("central depository services india", "central depository services", "cdsl"),
    "GROWW": ("billionbrains garage ventures", "groww"),
    "POLICYBZR": ("pb fintech", "policybazaar", "policy bazaar", "paisabazaar"),
    "HAVELLS": ("havells india", "havells"),
    "VOLTAS": ("voltas",),
    "DIXON": ("dixon technologies india", "dixon technologies", "dixon"),
    "POLYCAB": ("polycab india", "polycab"),
    "ASTRAL": ("astral limited", "astral pipes", "astral"),
    "SUPREMEIND": ("supreme industries",),
    "PIIND": ("pi industries",),
    "SRF": ("srf limited", "srf"),
    "DEEPAKNTR": ("deepak nitrite",),
    "SIEMENS": ("siemens india", "siemens"),
    "ABB": ("abb india", "abb"),
    "CGPOWER": ("cg power and industrial solutions", "cg power", "crompton greaves power"),
    "DLF": ("dlf limited", "dlf"),
    "LODHA": ("macrotech developers", "lodha developers", "lodha"),
    "GODREJPROP": ("godrej properties",),
    "OBEROIRLTY": ("oberoi realty",),
    "PRESTIGE": ("prestige estates projects", "prestige estates", "prestige"),
}
# First 6 are the Popular chips in the UI; the rest only break ranking ties
# for group queries ("bajaj", "adani", "tata") so the best-known company of
# the group comes first instead of the shortest symbol.
POPULAR_SYMBOLS = ("RELIANCE", "TCS", "HDFCBANK", "INFY", "SBIN",
                   "ICICIBANK", "BHARTIARTL", "ITC", "LT", "AXISBANK",
                   "KOTAKBANK", "HINDUNILVR", "BAJFINANCE", "MARUTI",
                   "ADANIENT", "SUNPHARMA", "TITAN", "ULTRACEMCO",
                   "NTPC", "ONGC", "TMPV", "TATASTEEL", "WIPRO",
                   "HCLTECH", "BAJAJFINSV", "ETERNAL", "DMART", "INDIGO",
                   "M&M", "POWERGRID", "COALINDIA", "LICI", "SBILIFE",
                   "HDFCLIFE", "ASIANPAINT", "NESTLEIND", "EICHERMOT",
                   "HEROMOTOCO", "TRENT", "HAL", "BEL", "IRCTC", "JIOFIN")
_POPULAR_RANK = {sym: i for i, sym in enumerate(POPULAR_SYMBOLS)}
HAND_NAMES = {
    "ITC": "ITC Limited", "SBIN": "State Bank of India",
    "SBICARD": "SBI Cards and Payment Services Limited",
    "LICI": "Life Insurance Corporation of India",
    "LICHSGFIN": "LIC Housing Finance Limited",
    "HINDUNILVR": "Hindustan Unilever Limited",
    "SAIL": "Steel Authority of India Limited", "UPL": "UPL Limited",
    "NYKAA": "FSN E-Commerce Ventures Limited (Nykaa)",
}


def normalize_text(text: str) -> str:
    """Lower-case, strip accents/punctuation; '&' -> 'and'. Word-safe output."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().replace("&", " and ").replace("'", "")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def clean_company_name(name: str) -> str:
    """Normalized company name with legal suffixes stripped from the end."""
    words = normalize_text(name).split()
    while len(words) > 1 and words[-1] in _SUFFIXES:
        words.pop()
    return " ".join(words)


def _aliases_for(symbol: str, company_name: str, extra: Iterable[str] = ()) -> tuple[str, ...]:
    aliases: list[str] = []
    def add(a: str) -> None:
        a = normalize_text(a)
        if a and a not in aliases and len(a) >= 2:
            aliases.append(a)
    add(company_name)
    add(clean_company_name(company_name))
    for a in HAND_ALIASES.get(symbol.upper(), ()): add(a)
    for a in extra: add(a)
    # Symbol itself only as an alias when it is not a common word; risky
    # symbols are still added but gated by the upper-case rule in matching.
    add(symbol)
    return tuple(sorted(aliases, key=len, reverse=True))


@dataclass(frozen=True)
class Security:
    symbol: str
    company_name: str
    isin: str = ""
    series: str = ""
    exchange: str = "NSE"
    sector: str = ""
    indices: tuple[str, ...] = field(default_factory=tuple)
    aliases: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict:
        return {**self.__dict__, "aliases": list(self.aliases), "indices": list(self.indices)}


@dataclass(frozen=True)
class StockMatch:
    symbol: str
    company_name: str
    matched_alias: str
    confidence: float          # 0..1 entity-match confidence
    relevance: float           # alias specificity/length based, 0..1
    start: int                 # span in normalized headline
    end: int

    def to_dict(self) -> dict:
        return dict(self.__dict__)


class Universe:
    def __init__(self, securities: Iterable[Security], source: str = "fallback"):
        self.securities = list(securities)
        self.source = source
        self.by_symbol = {s.symbol.upper(): s for s in self.securities}
        # alias -> securities, longest alias first for overlap suppression
        self._alias_index: list[tuple[str, Security]] = []
        for sec in self.securities:
            for alias in sec.aliases:
                self._alias_index.append((alias, sec))
        self._alias_index.sort(key=lambda x: len(x[0]), reverse=True)

    def __len__(self) -> int:
        return len(self.securities)

    def get(self, symbol: str) -> Optional[Security]:
        return self.by_symbol.get((symbol or "").upper())

    def popular(self, limit: int = 10) -> list[Security]:
        return [self.by_symbol[s] for s in POPULAR_SYMBOLS
                if s in self.by_symbol][:limit]

    def search(self, query: str, limit: int = 20) -> list[Security]:
        """Advanced search over the whole universe.

        Ranking: exact symbol/alias > popular & NIFTY names > symbol/name
        prefix > partial words > typo-tolerant fuzzy match. Handles
        "sbi", "hdfc bank", "tata mot" and "relince".
        """
        q = normalize_text(query)
        if not q:
            return self.popular(limit)
        qtokens = q.split()
        scored: list[tuple[tuple, Security]] = []
        for sec in self.securities:
            sym = sec.symbol.lower()
            name = normalize_text(sec.company_name)
            clean = clean_company_name(sec.company_name)
            aliases = sec.aliases
            # Exact-match quality inside tier 0: exact symbol first, then an
            # exact alias that the symbol/company name itself starts with
            # ("jio" -> JIOFIN before RELIANCE, whose "jio" is only a brand
            # alias), then any other exact alias.
            quality = 0
            if sym == q:
                tier = 0
            elif q in aliases:
                tier = 0
                quality = 1 if (sym.startswith(q) or name.startswith(q)
                                or clean.startswith(q)) else 2
            elif sym.startswith(q) or name.startswith(q) or clean.startswith(q):
                tier = 1
            elif any(a.startswith(q) for a in aliases):
                tier = 2
            elif q in sym or q in name:
                tier = 3
            elif all(any(tok in word for word in (sym + " " + name).split())
                     or tok in name or tok in sym for tok in qtokens):
                tier = 4
            elif any(q in a for a in aliases):
                tier = 5
            else:
                continue
            popular = _POPULAR_RANK.get(sec.symbol, 999)
            nifty = 0 if "NIFTY 50" in sec.indices else 1 if "NIFTY 500" in sec.indices else 2
            # Exact tier first; inside a tier popular/NIFTY first, then
            # shorter symbols (SBIN before SBICARD for "sbi" is handled by
            # exact alias; HDFCBANK before HDFCLIFE by popular rank).
            scored.append(((tier, quality, popular, nifty,
                            len(sec.symbol), sec.symbol), sec))
        if scored:
            scored.sort(key=lambda x: x[0])
            return [s for _, s in scored[:limit]]
        # Typo tolerance: fuzzy against symbol, clean name and aliases.
        fuzzy: list[tuple[float, Security]] = []
        for sec in self.securities:
            candidates = [sec.symbol.lower(), clean_company_name(sec.company_name)]
            candidates += [a for a in sec.aliases if len(a) >= 3]
            best = 0.0
            for cand in candidates:
                ratio = difflib.SequenceMatcher(None, q, cand).ratio()
                # Also compare against each word for multi-word names.
                for word in cand.split():
                    ratio = max(ratio, difflib.SequenceMatcher(None, q, word).ratio())
                best = max(best, ratio)
            if best >= 0.72:
                fuzzy.append((best, sec))
        fuzzy.sort(key=lambda x: (-x[0], _POPULAR_RANK.get(x[1].symbol, 999),
                                  x[1].symbol))
        return [s for _, s in fuzzy[:limit]]

    def match_stocks(self, headline: str, min_confidence: float = 0.55) -> list[StockMatch]:
        if not headline:
            return []
        norm = normalize_text(headline)
        padded = f" {norm} "
        upper_tokens = set(re.findall(r"\b[A-Z][A-Z0-9&-]{1,}\b", headline))
        candidates: list[StockMatch] = []
        for alias, sec in self._alias_index:
            if alias in RISKY_ALIASES and alias.upper() not in upper_tokens:
                continue
            needle = f" {alias} "
            start = padded.find(needle)
            while start != -1:
                s, e = start, start + len(alias)  # span in padded coords
                words = alias.split()
                if alias == normalize_text(sec.company_name):
                    conf = 0.97
                elif len(words) >= 3:
                    conf = 0.94
                elif len(words) == 2:
                    conf = 0.90
                elif alias == sec.symbol.lower():
                    conf = 0.88 if sec.symbol in upper_tokens else 0.72
                else:
                    conf = 0.82
                if alias in RISKY_ALIASES:
                    conf = min(conf, 0.80)
                relevance = round(min(1.0, 0.45 + 0.09 * len(words) + len(alias) / 90), 3)
                candidates.append(StockMatch(sec.symbol, sec.company_name, alias,
                                             round(conf, 3), relevance, s, e))
                start = padded.find(needle, start + 1)
        # Longest / most confident first; suppress overlaps (SBI Cards > SBI,
        # LIC Housing > LIC). Non-overlapping mentions of both are kept.
        candidates.sort(key=lambda m: (-(m.end - m.start), -m.confidence))
        kept: list[StockMatch] = []
        for cand in candidates:
            if cand.confidence < min_confidence:
                continue
            if any(cand.start < k.end and k.start < cand.end for k in kept):
                continue
            if any(k.symbol == cand.symbol for k in kept):
                continue
            kept.append(cand)
        return sorted(kept, key=lambda m: m.start)


def _fallback_securities() -> list[Security]:
    data = json.loads(FALLBACK_JSON.read_text(encoding="utf-8"))
    secs = []
    for row in data["stocks"]:
        symbol = row["symbol"].upper()
        aliases = row.get("aliases", [])
        name = HAND_NAMES.get(symbol) or (max(aliases, key=len).title() if aliases else symbol)
        secs.append(Security(symbol, name, aliases=_aliases_for(symbol, name, aliases)))
    return secs


def _pick(row: dict, *keys: str) -> str:
    lower = {str(k).strip().lower(): (v or "") for k, v in row.items() if k}
    for k in keys:
        if lower.get(k.lower(), "").strip():
            return str(lower[k.lower()]).strip()
    return ""



def _enrichment() -> dict[str, dict]:
    """Sector/index enrichment from official NSE index constituent CSVs in
    data/ (NIFTY 500 carries Industry; NIFTY 50 membership). Optional."""
    out: dict[str, dict] = {}
    for fname, index_name in (("nifty500_constituents.csv", "NIFTY 500"),
                              ("nifty50_constituents.csv", "NIFTY 50")):
        path = DATA_DIR / fname
        if not path.exists():
            continue
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                sym = _pick(row, "Symbol", "SYMBOL").upper()
                if not sym:
                    continue
                e = out.setdefault(sym, {"sector": "", "indices": []})
                industry = _pick(row, "Industry", "sector")
                if industry and not e["sector"]:
                    e["sector"] = industry
                if index_name not in e["indices"]:
                    e["indices"].append(index_name)
    return out

def load_universe(csv_path: str | Path | None = None) -> Universe:
    """Load NSE equity CSV if given/found, else the 187-ticker fallback.

    Accepted headers (case-insensitive): SYMBOL, NAME OF COMPANY/company_name,
    ISIN NUMBER/isin, SERIES, optional sector/industry.
    Fallback hand aliases are merged in for known symbols.
    """
    path: Optional[Path] = Path(csv_path) if csv_path else None
    if path is None and os.environ.get("STOCKSENSE_NSE_CSV"):
        path = Path(os.environ["STOCKSENSE_NSE_CSV"])
    if path is None:
        for name in CSV_CANDIDATES:
            if (DATA_DIR / name).exists():
                path = DATA_DIR / name
                break
    fallback = {s.symbol: s for s in _fallback_securities()}
    if path is None or not Path(path).exists():
        return Universe(fallback.values(), source="fallback-187")
    enrich = _enrichment()
    secs: list[Security] = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            symbol = _pick(row, "SYMBOL", "symbol", "ticker").upper()
            name = _pick(row, "NAME OF COMPANY", "company_name", "company", "name")
            if not symbol or not name:
                continue
            extra = fallback[symbol].aliases if symbol in fallback else ()
            secs.append(Security(
                symbol=symbol, company_name=name,
                isin=_pick(row, "ISIN NUMBER", "isin"),
                series=_pick(row, "SERIES", "series"),
                sector=_pick(row, "sector", "industry") or enrich.get(symbol, {}).get("sector", ""),
                indices=tuple(enrich.get(symbol, {}).get("indices", ())),
                aliases=_aliases_for(symbol, name, extra),
            ))
    if not secs:
        return Universe(fallback.values(), source="fallback-187 (empty CSV)")
    return Universe(secs, source=f"csv:{Path(path).name} ({len(secs)} securities)")


_DEFAULT: Optional[Universe] = None

def default_universe() -> Universe:
    global _DEFAULT
    if _DEFAULT is None:
        _DEFAULT = load_universe()
    return _DEFAULT


def match_stocks(headline: str, universe: Optional[Universe] = None,
                 min_confidence: float = 0.55) -> list[StockMatch]:
    return (universe or default_universe()).match_stocks(headline, min_confidence)


def search_stocks(query: str, limit: int = 20,
                  universe: Optional[Universe] = None) -> list[Security]:
    return (universe or default_universe()).search(query, limit)
