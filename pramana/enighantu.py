"""Fetch Nighaṇṭu chapters from e-Nighantu (NIIMH/CCRAS) once, keep them locally, parse them into verses (IAST).

    python -m pramana.enighantu fetch                  # every book in BOOKS
    python -m pramana.enighantu fetch --book MN --sthana 2
    python -m pramana.enighantu grep guḍūcī            # find a herb in the fetched chapters

e-Nighantu is "All Rights Reserved": the HTML stays in data/sources/enighantu/ (never committed) and every verse
is cited to its book and chapter. Then `python -m pramana.index build` adds the verses to the search index.

How the site works (checked 28 Nov 2026): POST scriptName, selSthana (varga), selAdhyaya (chapter),
selAdhi="pUrNa adhyAya" to <book>/?mod=read. Each word is in <div id="sloka_trans_N" class="hidden">…</div> in a
Roman scheme (guDUcI, shAkapiNDI, amRutA); a verse ends with "||N||".
"""
from __future__ import annotations

import argparse
import html
import os
import gzip
import re
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass

from .config import SOURCES_DIR
from .textutil import fold, nfc

BASE = "https://niimh.nic.in/ebooks/e-Nighantu/"
OUT = SOURCES_DIR / "enighantu"

# source_id -> (path under BASE, name). The site's start page serves Madanādi Nighaṇṭu ("madanAdi varga").
# E1: add the other books' paths (Bhāvaprakāśa, Dhanvantari, Kaiyadeva, Madanapāla, Rājavallabha, Sōḍhala)
# from the site's book menu; source ids must match the sheet's `sources` tab.
BOOKS = {
    "MN": ("", "Madanādi Nighaṇṭu"),
}

# The IKS project's downloads (data/sources/enighantu/<book>/<chapter>.html.gz, all 25 books): folder -> (source id,
# name), copied from the IKS repository (pipeline/paryaya/enighantu.py). Local use only: e-Nighantu is "Copyright
# CCRAS, All Rights Reserved" (research use, cite, don't republish), so these files are never committed and the
# public server does not download them.
IKS_BOOKS = {
    "bhavaprakashanighantu": ("BPN", "Bhāvaprakāśa Nighaṇṭu"),
    "dhanvantarinighantu": ("DhN", "Dhanvantari Nighaṇṭu"),
    "kaiyadevanighantu": ("KN", "Kaiyadeva Nighaṇṭu"),
    "madanapalanighantu": ("MPN", "Madanapāla Nighaṇṭu"),
    "rajanighantu": ("RN", "Rāja Nighaṇṭu"),
    "ashtanganighantu": ("AN", "Aṣṭāṅga Nighaṇṭu"),
    "amarakosha": ("AK", "Amarakośa"),
    "rajavallabhanighantu": ("RV", "Rājavallabha Nighaṇṭu"),
    "shodhalanighantu": ("SoN", "Sōḍhala Nighaṇṭu"),
    "madanadinighantu": ("MaN", "Madanādi Nighaṇṭu"),
    "camatkaranighantu": ("CaN", "Camatkāra Nighaṇṭu"),
    "dravyagunasangraha": ("DGS", "Dravyaguṇasaṅgraha"),
    "nighantushesha": ("NSe", "Nighaṇṭuśeṣa"),
    "paryayaratnamala": ("PRM", "Paryāyaratnamālā"),
    "madhavadravyaguna": ("MDG", "Mādhava Dravyaguṇa"),
    "laghunighantu": ("LaN", "Laghu Nighaṇṭu"),
    "shabdacandrika": ("ShC", "Śabdacandrikā"),
    "shivakosha": ("ShK", "Śivakośa"),
    "sarasvatinighantu": ("SaN", "Sarasvatī Nighaṇṭu"),
    "siddhamantra": ("SiM", "Siddhamantra"),
    "siddhasaranighantu": ("SSN", "Siddhasāra Nighaṇṭu"),
    "soushrutanighatu": ("SauN", "Sauśruta Nighaṇṭu"),
    "hrdudayadipakanighantu": ("HDN", "Hṛdayadīpaka Nighaṇṭu"),
    "abhidhanamanjari": ("AbM", "Abhidhānamañjarī"),
    "abhidhanaratnamala": ("ARM", "Abhidhānaratnamālā"),
}
SOURCE_NAMES = {sid: name for sid, name in IKS_BOOKS.values()} | {k: v[1] for k, v in BOOKS.items()}

WORD = re.compile(r'<div id="sloka_trans_\d+" class="hidden">(.*?)</div>', re.S)
TITLE = re.compile(r'<div id="sthAdhTitle">(.*?)</div>', re.S)
TRANS = re.compile(r'trans="([^"]*)"')
OPTIONS = re.compile(r'<select[^>]*name="(sel\w+)"[^>]*>(.*?)</select>', re.S)
OPTION = re.compile(r'<option[^>]*trans="([^"]*)"[^>]*value="([^"]*)"')
VERSE_END = re.compile(r"^\|\|\s*([\d.\-]+)\s*\|\|$")

# The site's Roman scheme -> IAST. Order matters (longest first).
_TILDE = [(re.compile(r"j~j"), "jñ"), (re.compile(r"~(?=[kg])"), "ṅ"), (re.compile(r"~(?=[cj])"), "ñ"),
          (re.compile(r"~"), "'")]   # "~" alone is the avagraha: vande~naMga -> vande'naṃga
_SCHEME = [("RU", "ṝ"), ("Ru", "ṛ"), ("Lu", "ḷ"), ("Sh", "ṣ"), ("sh", "ś"), ("A", "ā"), ("I", "ī"), ("U", "ū"), ("T", "ṭ"), ("D", "ḍ"),
           ("N", "ṇ"), ("M", "ṃ"), ("H", "ḥ"), ("L", "ḷ")]


def to_iast(s: str) -> str:
    s = html.unescape(s)
    for pat, rep in _TILDE:
        s = pat.sub(rep, s)
    for a, b in sorted(_SCHEME, key=lambda x: -len(x[0])):
        s = s.replace(a, b)
    return nfc(s)


@dataclass
class EVerse:
    source: str
    ref: str
    section: str
    text: str


# ------------------------------------------------------------------------------------------------ fetch
def _opener():
    """Use the OS certificate store when the `truststore` package is installed (Windows Python often lacks CAs)."""
    try:
        import truststore
        truststore.inject_into_ssl()
    except ImportError:
        pass


def _post(path: str, form: dict) -> str:
    _opener()
    data = urllib.parse.urlencode(form).encode()
    req = urllib.request.Request(BASE + path + "?mod=read", data=data,
                                 headers={"User-Agent": "pramana-research-script"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read().decode("utf-8", errors="replace")


def _form(sthana, adhyaya=None) -> dict:
    f = {"scriptName": "IAST", "selSthana": str(sthana), "selSthOld": str(sthana), "selAdhi": "pUrNa adhyAya"}
    if adhyaya is not None:
        f.update(selAdhyaya=str(adhyaya), selAdhOld=str(adhyaya))
    return f


def options(page: str, name: str) -> list[tuple[str, str]]:
    for sel, body in OPTIONS.findall(page):
        if sel == name:
            return [(v, t) for t, v in OPTION.findall(body)]
    return []


def fetch(source: str, sthanas: list[str] | None = None, pause: float = 1.0) -> list:
    path, _ = BOOKS[source]
    first = _post(path, _form(1))
    saved = []
    for sth, _title in options(first, "selSthana"):
        if sthanas and sth not in sthanas:
            continue
        page = _post(path, _form(sth))
        for adh, _t in options(page, "selAdhyaya") or [("1", "")]:
            out = OUT / f"{source}_{sth}_{adh}.html"
            if not out.exists():
                OUT.mkdir(parents=True, exist_ok=True)
                # write next to it, then rename: a failed or interrupted write never leaves a half chapter that
                # later runs would skip as "already saved" (review, 10 Dec 2026)
                part = out.with_name(out.name + ".part")
                try:
                    part.write_text(_post(path, _form(sth, adh)), encoding="utf-8")
                    os.replace(part, out)
                finally:
                    part.unlink(missing_ok=True)
                time.sleep(pause)
            saved.append(out)
            print(f"  {out.name}", flush=True)
    return saved


# ------------------------------------------------------------------------------------------------ parse
def parse_page(page: str, source: str) -> list[EVerse]:
    title = TITLE.search(page)
    section = " - ".join(to_iast(t) for t in TRANS.findall(title.group(1))) if title else ""
    verses, buf = [], []
    for raw in WORD.findall(page):
        w = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split())
        if not w:
            continue
        m = VERSE_END.match(w.replace(" ", ""))
        if m:
            if buf:
                verses.append(EVerse(source, f"{section} {m.group(1)}".strip(), section, to_iast(" ".join(buf))))
            buf = []
        else:
            buf.append(w)
    if buf:
        verses.append(EVerse(source, f"{section} (end)".strip(), section, to_iast(" ".join(buf))))
    return verses


def load_verses() -> list[EVerse]:
    out = []
    if not OUT.exists():
        return out
    for f in sorted(OUT.glob("*.html")):
        source = f.name.split("_", 1)[0]
        out += parse_page(f.read_text(encoding="utf-8"), source)
    for d in sorted(p for p in OUT.iterdir() if p.is_dir() and p.name in IKS_BOOKS):   # the IKS project's layout
        sid = IKS_BOOKS[d.name][0]
        for f in sorted(d.glob("*.html.gz")):
            with gzip.open(f, "rt", encoding="utf-8") as fh:
                out += parse_page(fh.read(), sid)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["fetch", "grep", "list"])
    ap.add_argument("word", nargs="?")
    ap.add_argument("--book", choices=sorted(BOOKS), action="append")
    ap.add_argument("--sthana", action="append")
    a = ap.parse_args(argv)
    if a.cmd == "fetch":
        for src in a.book or BOOKS:
            print(f"{src}: {BOOKS[src][1]}")
            fetch(src, a.sthana)
    elif a.cmd == "list":
        for v in load_verses():
            print(f"{v.source} {v.ref}: {v.text[:100]}")
    else:
        key = fold(a.word or "")[:-1]
        for v in load_verses():
            if key and key in fold(v.text):
                print(f"{v.source} {v.ref}: {v.text}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
