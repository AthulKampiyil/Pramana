"""English meanings of Sanskrit terms from the NAMASTE Standardised Ayurveda Terminology (downloaded by
`python -m pipeline.paryaya.sources` into data/sources/namaste/). Shown in the evidence panel and passed to
AyurParam with each verse, because the model reads English better than Sanskrit (HANDOFF §5.6).
Returns nothing when the file is not downloaded."""
from __future__ import annotations

from functools import lru_cache

from .config import SOURCES_DIR
from .textutil import fold

NAMASTE = SOURCES_DIR / "namaste" / "ayu_sat_table_combined.xlsx"


@lru_cache(maxsize=1)
def table() -> dict[str, str]:
    if not NAMASTE.exists():
        return {}
    import pandas as pd
    try:
        df = pd.read_excel(NAMASTE, dtype=str).fillna("")
    except Exception:  # noqa: BLE001 - optional data
        return {}
    if "term_iast" not in df or "w_trans" not in df:
        return {}
    out: dict[str, str] = {}
    for iast, tr in zip(df["term_iast"], df["w_trans"]):
        if iast and tr:
            out.setdefault(fold(iast), tr.strip())
    return out


def meaning(term: str) -> str:
    return table().get(fold(term), "")


def meanings(terms) -> dict[str, str]:
    out = {}
    for t in terms:
        m = meaning(t)
        if m:
            out[t] = m
    return out
