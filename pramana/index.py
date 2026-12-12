"""Verse index: every verse of the downloaded texts (SARIT Saṃhitās, GRETIL Nighaṇṭus and Amarakośa,
e-Nighantu chapters) plus the verses quoted in the data sheet, searchable with BM25 over IAST word stems.

    python -m pramana.index build      # writes data/index/verses.pkl (not committed)
    python -m pramana.index search guḍūcī medhya

Texts are downloaded with `python -m pipeline.paryaya.sources`. Without them the index holds only the sheet
verses, which is enough for the demo questions.
"""
from __future__ import annotations

import argparse
import bisect
import os
import math
import pickle
import re
import sys
import threading
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from pipeline.paryaya import sanskrit as sk

from .config import INDEX_DIR, SOURCES_DIR, get_settings
from .textutil import dev_to_iast, fold, has_devanagari, nfc

INDEX_FILE = INDEX_DIR / "verses.pkl"
VERSION = 4


@dataclass
class Doc:
    source: str
    ref: str
    section: str
    text: str            # IAST
    origin: str          # sarit | gretil | enighantu | sheet


def stem(tok: str) -> str:
    return fold(sk.key(tok))


def doc_tokens(text: str) -> list[str]:
    return [stem(t) for t in sk.tokens(nfc(text).replace("-", "")) if len(t) > 1]


# ------------------------------------------------------------------------------------------- building
def _corpus_docs() -> list[Doc]:
    docs: list[Doc] = []
    try:
        from pipeline.paryaya.corpus import load_all, load_samhitas
    except ImportError:
        return docs
    have = lambda *f: all((SOURCES_DIR / x).exists() for x in f)  # noqa: E731
    if have("caraka_sarit.xml", "susruta_sarit.xml", "astangahrdaya_sarit.xml"):
        for src, verses in load_samhitas().items():
            docs += [Doc(src, v.ref, v.section, v.text, "sarit") for v in verses]
    if have("rajanighantu.txt", "astanganighantu.txt", "bhavaprakasa.txt", "amarakosa.txt"):
        for src, verses in load_all().items():
            docs += [Doc(src, v.ref, v.section, v.text, "gretil") for v in verses]
    return docs


def _enighantu_docs() -> list[Doc]:
    try:
        from .enighantu import load_verses
    except ImportError:
        return []
    return [Doc(v.source, v.ref, v.section, v.text, "enighantu") for v in load_verses()]


def _commentary_docs() -> list[Doc]:
    from .commentary import load_passages
    return [Doc(p.source, p.ref, p.section, p.text, "commentary") for p in load_passages()]


def _sheet_docs() -> list[Doc]:
    from .graph import CLAIM_TABS, SheetKB
    kb, seen, docs = SheetKB(), set(), []
    for tab in CLAIM_TABS:
        df = kb.tabs.get(tab)
        if df is None or "verse_dev" not in df:
            continue
        for r in df.to_dict("records"):
            dev = r.get("verse_dev", "")
            key = (r["source_id"], r["verse_ref"])
            if not dev or key in seen:
                continue
            seen.add(key)
            text = dev_to_iast(dev) if has_devanagari(dev) else dev
            docs.append(Doc(r["source_id"], r["verse_ref"], "", text, "sheet"))
    return docs


def fingerprint() -> list:
    """What the index was built from: every text file (name, size, mtime) and the sheet. A changed or newly
    downloaded text makes the saved index stale, so it is rebuilt instead of silently reused (review, 10 Dec 2026)."""
    from .graph import SHEET
    files = sorted(f for f in SOURCES_DIR.rglob("*") if f.is_file() and not f.name.endswith(".part")) \
        if SOURCES_DIR.exists() else []
    files += [Path(SHEET)] if Path(SHEET).exists() else []
    return [(str(f.relative_to(f.anchor)), f.stat().st_size, int(f.stat().st_mtime)) for f in files]


def build(verbose: bool = True, save: bool = True) -> "VerseIndex":
    fp = fingerprint()
    docs = _corpus_docs() + _commentary_docs() + _enighantu_docs() + _sheet_docs()
    toks = [doc_tokens(d.text) for d in docs]
    if save:   # write next to the file, then rename: a reader never sees a half-written index
        INDEX_DIR.mkdir(parents=True, exist_ok=True)
        # one temporary name per process AND thread: two builds at once must not write into the same file
        tmp = INDEX_FILE.with_name(INDEX_FILE.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
        with open(tmp, "wb") as f:
            pickle.dump({"version": VERSION, "fingerprint": fp, "docs": [tuple(vars(d).values()) for d in docs],
                         "tokens": toks}, f)
        os.replace(tmp, INDEX_FILE)
    if verbose:
        by = Counter(f"{d.origin}:{d.source}" for d in docs)
        print(f"indexed {len(docs)} verses -> {INDEX_FILE}")
        for k, n in sorted(by.items()):
            print(f"  {k:20} {n}")
    return VerseIndex(docs, toks)


# --------------------------------------------------------------------------------------------- search
class VerseIndex:
    k1, b = 1.5, 0.75

    def __init__(self, docs: list[Doc], toks: list[list[str]]):
        self.docs, self.toks = docs, toks
        self.tf = [Counter(t) for t in toks]
        self.folded = [fold(d.text) for d in docs]
        self.len = [len(t) or 1 for t in toks]
        self.avg = sum(self.len) / max(len(self.len), 1)
        df = Counter(w for t in toks for w in set(t))
        n = len(docs)
        self.idf = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in df.items()}

    def bm25(self, i: int, qstems: list[str]) -> float:
        tf, L, s = self.tf[i], self.len[i], 0.0
        for w in qstems:
            f = tf.get(w, 0)
            if f:
                s += self.idf.get(w, 0) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * L / self.avg))
        return s

    def lookup(self, source: str, ref: str) -> Doc | None:
        """The indexed verse with exactly this source and reference (dashes and diacritics folded), or None."""
        if not hasattr(self, "_by_ref"):
            by: dict[tuple[str, str], Doc] = {}
            for d in self.docs:
                by.setdefault((d.source, ref_key(d.ref)), d)
            self._by_ref = by
        return self._by_ref.get((source, ref_key(ref)))

    AMBIGUOUS_DF = 150         # a name stem found in more verses than this is mostly another word
    STRONG_NAMES = {"guduc", "amrt"}   # Paryāya Finder seeds (find_synonyms.SEEDS): kept even when common

    def name_keys(self, names: list[str], vocab: tuple[str, ...] = ()) -> list[tuple[str, float]]:
        """Folded name stems to look for inside verses (compounds included). The main name weighs most.
        Names that are also common words (śyāmā, rasāyanī, jvarāri ~ jvara) or prefixes of the search
        vocabulary (vayaḥsthā ~ vayaḥsthāpana) are dropped; common seed names (amṛtā) count half."""
        return self._name_keys(tuple(names), tuple(fold(v) for v in vocab))

    @lru_cache(maxsize=64)
    def _name_keys(self, names: tuple, vocab: tuple) -> list[tuple[str, float]]:
        out = {}
        for k, n in enumerate(names):
            f = fold(n) if " " not in n.strip() else ""
            if len(f) < 5 or not f.isascii() or not f.isalpha():
                continue
            key = f[:-1]
            if key in out or any(v.startswith(key) for v in vocab):
                continue
            df = sum(1 for t in self.folded if key in t)
            if k == 0:
                out[key] = 3.0
            elif df > self.AMBIGUOUS_DF:
                if key in self.STRONG_NAMES:
                    out[key] = 0.5
            else:
                out[key] = 1.0
        return list(out.items())

    PREFIX_MIN, PREFIX_MAX = 7, 25

    def expand(self, qstems: list[str]) -> list[str]:
        """Long query stems also match the words they begin (kalpanāviśeṣa -> kalpanāviśeṣeṇa)."""
        if not hasattr(self, "_vocab"):
            self._vocab = sorted(self.idf)
        out = list(qstems)
        for q in qstems:
            if len(q) >= self.PREFIX_MIN:
                i = bisect.bisect_left(self._vocab, q)
                n = 0
                while i < len(self._vocab) and self._vocab[i].startswith(q) and n < self.PREFIX_MAX:
                    out.append(self._vocab[i])
                    i, n = i + 1, n + 1
        return list(dict.fromkeys(out))

    def search(self, terms: list[str], herb_names: list[str] | None = None, k: int = 10,
               require_herb: bool = True, origins: set[str] | None = None) -> list[tuple[Doc, float]]:
        qstems = self.expand(list(dict.fromkeys(stem(t) for t in terms if t)))
        names = self.name_keys(herb_names or [], tuple(terms))
        scored = []
        for i in range(len(self.docs)):
            if origins and self.docs[i].origin not in origins:
                continue
            herb = sum(w for key, w in names if key in self.folded[i])
            if names and require_herb and not herb:
                continue
            s = self.bm25(i, qstems) + min(herb, 4.0)
            if s > 0:
                scored.append((s, i))
        scored.sort(reverse=True)
        out, seen = [], set()
        for s, i in scored:
            d = self.docs[i]
            key = (d.source, d.ref)
            if key in seen:
                continue
            seen.add(key)
            out.append((d, round(s, 3)))
            if len(out) >= k:
                break
        return out


def ref_key(ref: str) -> str:
    """A verse reference for comparing: case, diacritics, dash kind and spacing ignored. Not fold(), which merges
    doubled letters and so made "Sū 4.18" equal "Sū 4.188" (review, 12 Dec 2026)."""
    s = unicodedata.normalize("NFD", nfc(ref).lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.replace("–", "-").replace("—", "-").split())


def find_inside_words(idx: "VerseIndex", words: list[str], herb_names: list[str], k: int = 4) -> list[tuple]:
    """Verses that contain one of `words` anywhere, also inside a compound (gulmānāhāmavātāṃśca holds āmavāta),
    and name the herb. Word search (BM25) misses compounds; this is a plain scan, ~0.1 s over 39k verses."""
    stems = [fold(w)[:-1] for w in words if len(fold(w)) >= 5]
    names = idx.name_keys(herb_names, tuple(words)) if herb_names else []
    out = []
    for i, d in enumerate(idx.docs):
        f = idx.folded[i]
        spots = [m.start() for st in stems for m in re.finditer(re.escape(st), f)]
        if not spots:
            continue
        herb = [m.start() for key, _ in names for m in re.finditer(re.escape(key), f)]
        if names and not herb:
            continue
        # closest herb mention to the word, in characters: "guḍūcyā … āmavāta" in one line beats a long passage
        # that names both far apart
        gap = min((abs(a - b) for a in spots for b in herb), default=0)
        out.append((d, round(10.0 / (1.0 + gap / 40.0), 3)))
    out.sort(key=lambda x: -x[1])
    return out[:k]


_INDEX_LOCK = threading.Lock()


def get_index() -> VerseIndex:
    """The saved index if it matches the texts on disk; otherwise rebuilt and saved. With PRAMANA_FETCH_TEXTS=1
    (the public server) the missing texts are downloaded first, so the first build is the full corpus.
    The lock makes the API's request threads and the warm-up thread wait for ONE load/build instead of each
    building the 39k-verse index at once (review, 10 Dec 2026)."""
    with _INDEX_LOCK:
        return _load_index()


get_index.cache_clear = lambda: _load_index.cache_clear()   # tests reset it as before


@lru_cache(maxsize=1)
def _load_index() -> VerseIndex:
    if os.environ.get("PRAMANA_FETCH_TEXTS") == "1":
        from pipeline.paryaya import sources
        sources.ensure(names=sources.INDEX_TEXTS)
    if INDEX_FILE.exists():
        try:
            with open(INDEX_FILE, "rb") as f:
                data = pickle.load(f)
            if data.get("version") == VERSION and data.get("fingerprint") == fingerprint():
                return VerseIndex([Doc(*t) for t in data["docs"]], data["tokens"])
        except Exception:  # noqa: BLE001 - a broken file is rebuilt
            pass
    return build(verbose=False)


# ------------------------------------------------------------------------------------------ embeddings
class Embedder:
    """Optional multilingual sentence embeddings (search only; never writes text). PRAMANA_EMBED_MODEL."""

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name, device="cpu")
        self.e5 = "e5" in model_name.lower()

    def encode(self, texts: list[str], query: bool = False):
        prefix = ("query: " if query else "passage: ") if self.e5 else ""
        return self.model.encode([prefix + t for t in texts], normalize_embeddings=True)


_EMBED_LOCK = threading.Lock()


def get_embedder() -> Embedder | None:
    with _EMBED_LOCK:       # one model load, even when several requests arrive first at the same moment
        return _load_embedder()


get_embedder.cache_clear = lambda: _load_embedder.cache_clear()


@lru_cache(maxsize=1)
def _load_embedder() -> Embedder | None:
    name = get_settings().embed_model
    if not name:
        return None
    try:
        return Embedder(name)
    except Exception as e:  # noqa: BLE001 - BM25 still works
        print(f"[pramana] embedding model unavailable ({e}); using BM25 only", flush=True)
        return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "search"])
    ap.add_argument("terms", nargs="*")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        build()
        return
    idx = get_index()
    for d, s in idx.search(a.terms, herb_names=None, k=10, require_herb=False):
        print(f"{s:6.2f}  {d.source} {d.ref}  {d.text[:120]}")


if __name__ == "__main__":
    sys.exit(main())
