"""Live (type-ahead) search payload for the custom Streamlit component.

The component runs entirely in the browser: Python sends one compact
row per security and JavaScript ranks suggestions on every keystroke,
so results appear while typing (j -> ji -> jio) with no Enter press
and no server round-trip per letter.

Row shape (arrays, not dicts, to keep the payload small):
    [symbol, company_name, sector, "alias1|alias2|...", popular_rank,
     nifty_rank]
popular_rank: index in POPULAR_SYMBOLS, else 999.
nifty_rank: 0 = NIFTY 50, 1 = NIFTY 500, 2 = neither.
"""
from __future__ import annotations

from pathlib import Path

from .nse_universe import POPULAR_SYMBOLS, normalize_text

COMPONENT_DIR = Path(__file__).resolve().parent / "components" / "live_search"
_POPULAR_RANK = {sym: i for i, sym in enumerate(POPULAR_SYMBOLS)}


def live_search_payload(universe) -> list[list]:
    """Compact, JSON-serialisable rows for every security."""
    rows = []
    for sec in universe.securities:
        # Aliases already include company/clean-name/symbol; drop the
        # ones the browser can derive itself to shrink the payload.
        skip = {normalize_text(sec.company_name), sec.symbol.lower()}
        aliases = [a for a in sec.aliases if a not in skip]
        nifty = (0 if "NIFTY 50" in sec.indices
                 else 1 if "NIFTY 500" in sec.indices else 2)
        rows.append([
            sec.symbol,
            sec.company_name,
            sec.sector or "Unclassified",
            "|".join(aliases),
            _POPULAR_RANK.get(sec.symbol, 999),
            nifty,
        ])
    return rows
