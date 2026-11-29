"""Cakrapāṇidatta's Āyurvedadīpikā on the Carakasaṃhitā (SARIT TEI, CC BY-SA 3.0), as searchable passages.

Demo 3 ("why juice and not powder?") needs the commentators' reasoning, which the root text does not give.
The file is downloaded by `python -m pipeline.paryaya.sources` (cakrapani_sarit.xml); source id `CS-AD`
as in the sheet's `sources` tab.

Structure of the file: <div type="sthāna" n> / <div type="adhyaya" n> / <div type="commentary"> holding
<p ana="vyakhya"> (the commentary, ending in ||verse||) and <quote type="base-text" n> (the root verse).
Long commentaries are cut at daṇḍas into passages of about CHUNK characters: "Vi 1.10 (2)" is the second
passage of the commentary on Vimāna 1.10.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from .config import SOURCES_DIR
from .textutil import nfc

FILE = SOURCES_DIR / "cakrapani_sarit.xml"
SOURCE_ID = "CS-AD"
TEI = "{http://www.tei-c.org/ns/1.0}"
STHANA = ["Sū", "Ni", "Vi", "Śā", "In", "Ci", "Ka", "Si"]   # as in pipeline/paryaya/corpus.py
CHUNK = 450
VERSE_MARK = re.compile(r"\|\|\s*(\d+(?:-\d+)?)\s*\|\|")


@dataclass
class Passage:
    source: str
    ref: str
    section: str
    text: str


def _text(el) -> str:
    parts = [el.text or ""]
    for ch in el:
        if ch.tag.replace(TEI, "") not in ("note", "quote"):
            parts.append(_text(ch))
        parts.append(ch.tail or "")
    return "".join(parts)


def _chunks(text: str, size: int = CHUNK) -> list[str]:
    pieces = [p.strip() for p in re.split(r"(?<=\|)", text) if p.strip()]
    out, cur = [], ""
    for p in pieces:
        if cur and len(cur) + len(p) > size:
            out.append(cur.strip())
            cur = ""
        cur += " " + p
    if cur.strip():
        out.append(cur.strip())
    return out


def load_passages() -> list[Passage]:
    if not FILE.exists():
        return []
    root = ET.parse(FILE).getroot()
    out: list[Passage] = []
    for sth in root.iter(TEI + "div"):
        if sth.get("type") != "sthāna":
            continue
        try:
            sname = STHANA[int(sth.get("n")) - 1]
        except (TypeError, ValueError, IndexError):
            continue
        for adh in sth.iter(TEI + "div"):
            if adh.get("type") != "adhyaya":
                continue
            chap = adh.get("n", "?")
            for com in adh.iter(TEI + "div"):
                if com.get("type") != "commentary":
                    continue
                quotes = [q.get("n") for q in com.iter(TEI + "quote") if q.get("n")]
                for p in com.iter(TEI + "p"):
                    raw = " ".join(nfc(_text(p)).replace("+", "'").split())
                    if not raw:
                        continue
                    marks = VERSE_MARK.findall(raw)
                    verse = marks[-1] if marks else (quotes[0] if quotes else com.get("n", "?"))
                    raw = VERSE_MARK.sub("", raw).strip()
                    ref = f"{sname} {chap}.{verse}"
                    chunks = _chunks(raw)
                    for k, c in enumerate(chunks, 1):
                        out.append(Passage(SOURCE_ID, ref if len(chunks) == 1 else f"{ref} ({k})",
                                           f"{sname} {chap}", c))
    return out
