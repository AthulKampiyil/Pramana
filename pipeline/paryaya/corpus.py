"""Parse GRETIL plain-text files into verses with references."""
import re
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass

from .sources import path


@dataclass
class Verse:
    source: str      # our source_id (RN, AN, AK, BPN, CS)
    ref: str         # verse reference as printed in the edition / e-text
    section: str     # chapter heading (varga), if known
    text: str        # IAST text
    index: int       # position in the file (for neighbours)


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def _body(fname: str) -> str:
    raw = _nfc(path(fname).read_text(encoding="utf-8"))
    i = raw.find("# Text")
    return raw[i + len("# Text"):] if i >= 0 else raw


# ---- texts with "… // ref" verse ends (Rājanighaṇṭu, Aṣṭāṅganighaṇṭu, Bhāvaprakāśa, Caraka)
_REF_END = re.compile(r"//\s*([A-Za-z_]*[\d][\w.]*)")
_HEADER = re.compile(r"^[^/\d()]{3,80},\s*[^/\d()]{3,80}$")


def parse_slash(fname: str, source: str, add_section: bool = False) -> list[Verse]:
    verses, buf, section = [], [], ""
    for line in _body(fname).splitlines():
        s = line.strip()
        if not s:
            continue
        if "/" not in s and _HEADER.match(s):
            section = s.split(",", 1)[1].strip()
            buf = []
            continue
        pos = 0
        for m in _REF_END.finditer(s):
            buf.append(s[pos:m.start()])
            text = " ".join(" ".join(buf).replace("/", " ").split())
            ref = m.group(1)
            if add_section:  # edition numbers restart per chapter -> prefix the chapter name
                ref = f"{section} {ref}".strip()
            verses.append(Verse(source, ref, section, text, len(verses)))
            buf, pos = [], m.end()
        rest = s[pos:].strip()
        if rest:
            buf.append(rest)
    return verses


# ---- Amarakośa: "(2.4.261) half-verse"
_AK_REF = re.compile(r"\((\d+\.\d+\.\d+)\)")


def parse_amarakosa(fname: str = "amarakosa.txt") -> list[Verse]:
    verses, section = [], ""
    for line in _body(fname).splitlines():
        s = line.strip()
        if not s:
            continue
        m = re.match(r"^##\s*(.+?)\s*##", s)
        if m:
            section = m.group(1)
        parts = _AK_REF.split(s)
        # parts = [before, ref1, text1, ref2, text2, ...]
        for k in range(1, len(parts) - 1, 2):
            text = " ".join(re.sub(r"##.*?##", " ", parts[k + 1]).replace("|", " ").split())
            if text:
                verses.append(Verse("AK", parts[k], section, text, len(verses)))
    return verses


# ---- SARIT TEI editions of the Saṃhitās: verse/prose elements carry xml:id like Ca.6.1.3.30, Ah.6.39.044a
TEI = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
TEXT_TAGS = {"l", "p", "ab"}           # elements holding text; <lg> is a container of <l>
SKIP_TAGS = {"note", "label", "bibl", "ref", "fw"}
# sthāna numbers in the SARIT ids -> the abbreviations used in the sheet (e.g. CS "Ci 1.3.30", AH "Ut 39.44")
STHANA = {
    "Ca": ["Sū", "Ni", "Vi", "Śā", "In", "Ci", "Ka", "Si"],
    "Su": ["Sū", "Ni", "Śā", "Ci", "Ka", "Ut"],
    "Ah": ["Sū", "Śā", "Ni", "Ci", "Ka", "Ut"],
}
_SARIT_ID = re.compile(r"^(Ca|Su|Ah)\.(\d+)\.([\d.]+?)([a-z]*)$")


def _text_of(el) -> str:
    parts = [el.text or ""]
    for ch in el:
        if ch.tag.replace(TEI, "") not in SKIP_TAGS:
            parts.append(_text_of(ch))
        parts.append(ch.tail or "")
    return "".join(parts)


def sarit_ref(xml_id: str) -> str | None:
    """'Ca.6.1.3.30' -> 'Ci 1.3.30'; 'Ah.6.39.044a' -> 'Ut 39.44'; None if not a verse id."""
    m = _SARIT_ID.match(xml_id)
    if not m:
        return None
    work, sthana, rest = m.group(1), int(m.group(2)), m.group(3)
    names = STHANA[work]
    if not 1 <= sthana <= len(names):
        return None
    nums = ".".join(str(int(x)) for x in rest.split(".") if x)
    return f"{names[sthana - 1]} {nums}"


def parse_tei(fname: str, source: str) -> list[Verse]:
    """One Verse per verse/prose number. Half-verses (…044a, …044c) are joined; a text element without
    an id is added to the verse before it."""
    root = ET.parse(path(fname)).getroot()
    order, texts = [], {}
    state = {"ref": None}

    def add(ref, text):
        text = " ".join(_nfc(text).replace("/", " ").replace("|", " ").split())
        if not ref or not text:
            return
        if ref not in texts:
            order.append(ref)
            texts[ref] = []
        texts[ref].append(text)

    def walk(el):
        tag = el.tag.replace(TEI, "")
        if tag in ("teiHeader", "note"):
            return
        ref = sarit_ref(el.get(XML_ID, ""))
        if ref:
            state["ref"] = ref
        if tag in TEXT_TAGS:
            add(state["ref"], _text_of(el))
            return
        for ch in el:
            walk(ch)

    walk(root)
    verses = []
    for i, ref in enumerate(order):
        section = ref.rsplit(".", 1)[0]          # e.g. "Ci 1.3" (chapter)
        verses.append(Verse(source, ref, section, re.sub(r"\s*\d+\s*$", "", " ".join(texts[ref])), i))
    return verses


def load_samhitas() -> dict[str, list[Verse]]:
    """The Bṛhat Trayī from SARIT (complete root texts, no commentaries)."""
    return {
        "CS": parse_tei("caraka_sarit.xml", "CS"),
        "SS": parse_tei("susruta_sarit.xml", "SS"),
        "AH": parse_tei("astangahrdaya_sarit.xml", "AH"),
    }


def load_everything() -> dict[str, list[Verse]]:
    """Nighaṇṭus + Amarakośa + Saṃhitās. (load_all() stays Nighaṇṭus-only for the synonym finder.)"""
    return {**load_all(), **load_samhitas()}


def load_all() -> dict[str, list[Verse]]:
    return {
        "RN": parse_slash("rajanighantu.txt", "RN"),
        "AN": parse_slash("astanganighantu.txt", "AN"),
        "BPN": parse_slash("bhavaprakasa.txt", "BPN", add_section=True),
        "AK": parse_amarakosa(),
    }
