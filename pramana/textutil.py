"""Small text helpers shared by synonyms, retrieval and the verifier."""
from __future__ import annotations

import re
import unicodedata

from indic_transliteration import sanscript

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_ASCII_FIXES = [("sh", "s"), ("ch", "c"), ("aa", "a"), ("ii", "i"), ("ee", "i"), ("uu", "u"), ("oo", "u"),
                ("ri", "r"), ("ru", "r")]

STOPWORDS = set("""
a an the and or of to in on for with by from is are was were be been being it its this that these those as at
which what who whom whose how why when where can could should would may might will shall do does did not no
than then there their they them he she his her you your we our i me my also about into over under such only
very more most other same each any all both some per used use using given gives give says say said state states
stated text texts according verse verses
""".split())


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")


def has_devanagari(s: str) -> bool:
    return bool(DEVANAGARI.search(s or ""))


def dev_to_iast(s: str) -> str:
    return nfc(sanscript.transliterate(s, sanscript.DEVANAGARI, sanscript.IAST))


def iast_to_dev(s: str) -> str:
    return sanscript.transliterate(s, sanscript.IAST, sanscript.DEVANAGARI)


def fold(s: str) -> str:
    """Lower-case ASCII key: 'Guḍūcī' -> 'guduci', 'amṛtā' -> 'amrta', 'Guduchi' -> 'guduci'."""
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("ṁ", "m").replace("ḥ", "h")
    for a, b in _ASCII_FIXES:
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)   # collapse doubled letters (giloy / gilloy)


def words(s: str) -> list[str]:
    """Word tokens (keeps IAST and Devanagari letters together)."""
    return [w for w in re.split(r"[^\wऀ-ॿ̀-ͯ]+", nfc(s).lower()) if w]


def content_words(s: str) -> list[str]:
    return [w for w in words(s) if w not in STOPWORDS and not w.isdigit() and len(w) > 1]


def folded_content(s: str) -> set[str]:
    return {fold(w) for w in content_words(s)}


_ABBREV = re.compile(r"\b(no|nos|vol|p|pp|ed|eds|cf|e\.g|i\.e|viz|etc|ch|ref|refs|Dr|St)\.$", re.I)
# One citation bracket: [E1], (E1), [E1, E2], [E1; E2], [E1-E3], [E1–E3]. verify.py reads the same pattern.
CITE_ITEM = r"E\d+(?:\s*[-–]\s*E?\d+)?"
CITE_BRACKET = rf"[\[(]\s*{CITE_ITEM}(?:\s*[,;]\s*{CITE_ITEM})*\s*[\])]"
_SENT_END = re.compile(rf"[.!?।॥]((?:\s*{CITE_BRACKET})*)\s+(?=[A-Zऀ-ॿ\"'(])")


def split_sentences(s: str) -> list[str]:
    """Split after . ! ? । ॥ (keeping citations written after the full stop, e.g. "… svarasa. [E1]", with it)."""
    s = " ".join((s or "").split())
    out, start = [], 0
    for m in _SENT_END.finditer(s):
        out.append(s[start:m.end()].strip())
        start = m.end()
    out.append(s[start:].strip())
    merged: list[str] = []
    for p in out:   # "verse no. TBD", "e.g. …": an abbreviation is not a sentence end
        if merged and _ABBREV.search(merged[-1]):
            merged[-1] += " " + p
        else:
            merged.append(p)
    return [p for p in merged if p]
