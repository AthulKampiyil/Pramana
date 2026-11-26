"""Sanskrit helpers: Monier-Williams lexicon, name normalisation, compound splitting, number words.

All text is IAST (NFC). These are heuristics: every result is evidence for an expert, not a decision.
"""
import json
import re
import unicodedata
from collections import defaultdict
from functools import lru_cache

from indic_transliteration import sanscript

from .sources import SRC_DIR, path

MW_INDEX = SRC_DIR / "mw_index.json"


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def to_dev(iast: str) -> str:
    return sanscript.transliterate(iast, sanscript.IAST, sanscript.DEVANAGARI)


# ------------------------------------------------------------------ MW lexicon
def _build_mw_index() -> dict:
    txt = path("mw.txt").read_text(encoding="utf-8")
    bots: dict[str, set] = defaultdict(set)
    for k1, body in re.findall(r"<L>[^\n]*?<k1>([^<\n]+)[^\n]*\n(.*?)<LEND>", txt, re.S):
        head = nfc(sanscript.transliterate(k1, sanscript.SLP1, sanscript.IAST))
        found = {" ".join(b.split()).strip(" .,;").lower() for b in re.findall(r"<bot>([^<]+)</bot>", body)}
        bots[head] |= found
    data = {h: sorted(b) for h, b in bots.items()}
    MW_INDEX.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


@lru_cache(maxsize=1)
def mw() -> dict:
    """IAST headword -> list of botanical names given by Monier-Williams."""
    if MW_INDEX.exists():
        return json.loads(MW_INDEX.read_text(encoding="utf-8"))
    print("building Monier-Williams index (one time, ~1 min) …", flush=True)
    return _build_mw_index()


def in_mw(stem: str) -> bool:
    return stem in mw()


# ------------------------------------------------------------ normalisation
PARTICLES = {
    "ca", "tathā", "tathaiva", "syāt", "syāc", "syād", "syān", "api", "tu", "eva", "iti", "ity", "eṣā", "eṣa",
    "uktā", "uktam", "uktaṃ", "ukta", "proktā", "proktam", "smṛtā", "smṛtaḥ", "smṛtam", "jñeyā", "jñeyaḥ",
    "jñeyam", "jñeyaṃ", "saiva", "sā", "saḥ", "sa", "tat", "tad", "atha", "vā", "punaḥ", "cāpi", "ceti", "cet",
    "kathyate", "kathitā", "procyate", "ucyate", "nigadyate", "matā", "mataḥ", "matam", "iṣyate", "bhavet",
    "nāma", "ittham", "iha", "kramāt", "budhaiḥ", "tataḥ", "evaṃ", "evam", "ayam", "iyam", "idam", "cātha",
    "caiva", "ceyam", "apare", "pare", "tvanyā", "tv", "ubhe", "dvidhā", "kiṃcit",
}
VARIETY_MARKERS = {"anyā", "anyat", "anyad", "aparā", "anye", "anyaḥ", "dvitīyā", "pūrvā", "uttarā", "tvanyā"}

PROPERTY_WORDS = {
    "himā", "hima", "himaḥ", "himam", "śītā", "śīta", "śītalā", "śītalam", "śītalaḥ", "uṣṇā", "uṣṇa", "uṣṇaḥ",
    "uṣṇam", "tiktā", "tikta", "tiktaḥ", "tiktam", "kaṭuḥ", "kaṭukā", "kaṭu", "kaṭvī", "madhurā", "madhuraḥ",
    "madhuram", "kaṣāyā", "kaṣāyaḥ", "kaṣāyam", "guruḥ", "guru", "gurvī", "laghuḥ", "laghu", "laghvī",
    "svādvī", "svāduḥ", "snigdhā", "rūkṣā", "tīkṣṇā", "uṣṇavīryā", "rucyā", "rucyam", "dīpanī", "dīpanam",
    "balyā", "balyam", "vṛṣyā", "vṛṣyam", "medhyā", "medhākṛt", "rasāyanī", "pittalā", "cakṣuṣyā", "cakṣuṣyam",
    "grāhiṇī", "grāhī", "sarā", "vīryā", "vipāke", "pāke",
    # action verbs: "X removes …"
    "hanti", "haret", "harati", "jayet", "jayati", "nāśayet", "nāśayati", "śamayet", "śamayati", "apohati",
    "nihanti", "kurute", "karoti", "vinihanti", "hareta",
}
JOINED_PARTICLES = {"tattu", "yattu", "tacca", "tatra", "yatra", "sāpi", "kvāpi", "cāpi", "cātra", "caiva"}
PROPERTY_SUFFIXES = ("ghnī", "ghnaḥ", "ghnam", "ghna", "hṛt", "hṛd", "nut", "jit", "jid", "apahā", "āpahā",
                     "apaham", "āpaham", "nāśinī", "nāśanī", "nāśanaḥ", "nāśanam", "hāriṇī", "harī", "haraḥ",
                     "karī", "kṛt", "kārakaḥ", "kāriṇī", "pradā", "pradaḥ", "dāyinī", "śamanī", "praśamanī")

COUNT_MARKERS = re.compile(r"(nāma|nāmabhi|bhidh|saṃjñ|saṃmit|sammit|āhvay|saṃkhy)")
NUMBER_WORDS = {  # longest first matters
    "dvātriṃśat": 32, "ekatriṃśat": 31, "triṃśat": 30, "ekonatriṃśat": 29, "aṣṭāviṃśati": 28,
    "saptaviṃśati": 27, "ṣaḍviṃśati": 26, "pañcaviṃśati": 25, "caturviṃśati": 24, "trayoviṃśati": 23,
    "dvāviṃśati": 22, "ekaviṃśati": 21, "viṃśati": 20, "ekonaviṃśati": 19, "aṣṭādaśa": 18, "saptadaśa": 17,
    "ṣoḍaśa": 16, "pañcadaśa": 15, "caturdaśa": 14, "trayodaśa": 13, "dvādaśa": 12, "ekādaśa": 11, "daśa": 10,
    "nava": 9, "aṣṭa": 8, "aṣṭā": 8, "sapta": 7, "ṣaḍ": 6, "ṣaṭ": 6, "pañca": 5, "catur": 4, "tri": 3,
    # bhūtasaṃkhyā (word-numerals)
    "vasu": 8, "rudra": 11, "arka": 12, "sūrya": 12, "ravi": 12, "manu": 14, "tithi": 15, "diś": 10, "dik": 10,
    "rasa": 6, "ṛtu": 6, "bāṇa": 5, "iṣu": 5, "veda": 4, "muni": 7, "nidhi": 9, "graha": 9, "nṛpa": 16,
    "bhūpa": 16, "viśva": 13,
}


def key(word: str) -> str:
    """Rough comparison key: drop one final consonant/visarga, then one final vowel (guḍūcy ~ guḍūcī)."""
    w = re.sub(r"(ḥ|ṃ|m|r|y|v|d|t|c|n|ś|s)$", "", word)
    w2 = re.sub(r"(ā|a|ī|i|ū|u|e|o)$", "", w)
    return w2 if len(w2) >= 3 else w


def tokens(text: str) -> list[str]:
    text = text.replace("'", " ").replace("’", " ")
    return [t for t in re.split(r"[\s/|,;.()\[\]0-9_]+", text.lower()) if t]


def _m(t: str) -> str:
    return t[:-1] + "m" if t.endswith("ṃ") else t


def is_property_token(t: str) -> bool:
    t = _m(t)
    return t in PROPERTY_WORDS or (len(t) > 5 and t.endswith(PROPERTY_SUFFIXES))


def is_action_token(t: str) -> bool:
    """Suffix-based action words (…ghnī, …hṛt, …apahā) – never names, even inside name verses."""
    t = _m(t)
    return len(t) > 5 and t.endswith(PROPERTY_SUFFIXES)


def is_property_verse(text: str) -> bool:
    return sum(is_property_token(t) for t in tokens(text)) >= 2


def _number_in(t: str):
    t = t[:-1] + "t" if t.endswith("d") else t
    for word, n in NUMBER_WORDS.items():
        if word in t:
            return n
    return None


def stated_count(text: str):
    """Return (count_or_None, phrase) if the verse states how many names were given.

    phrase = the LAST word containing a 'name/called/numbered' marker (names like lokasaṃjñikā come earlier).
    """
    toks = tokens(text)
    markers = [k for k, t in enumerate(toks) if COUNT_MARKERS.search(t)]
    if not markers:
        return None, ""
    k = markers[-1]
    n = _number_in(toks[k])
    if n is None:  # number as a separate word just before: "ekatriṃśad ihābhidhāḥ"
        for t in toks[max(0, k - 3):k]:
            n = _number_in(t) if len(t) <= 14 else None
            if n and n > 2:
                break
            n = None
    return n, toks[k]


def _ending_variants(tok: str) -> list[str]:
    """Undo nominative endings and external sandhi at the end of a word."""
    out = [tok]
    rules = [
        ("yapi", ["ī", "i"]), ("vapi", ["ū", "u"]), ("āpi", ["ā", "a"]),        # … + api
        ("aḥ", ["a"]), ("aṃ", ["a"]), ("am", ["a"]), ("iḥ", ["i"]), ("uḥ", ["u"]), ("ḥ", [""]),
        ("o", ["a"]), ("aś", ["a"]), ("as", ["a"]), ("ar", ["a"]), ("ur", ["u"]), ("ir", ["i"]),
        ("y", ["ī", "i"]), ("v", ["ū", "u"]), ("d", ["t", ""]), ("c", ["t", ""]), ("ṃ", [""]), ("m", [""]),
        ("ān", ["a"]), ("ā", ["a"]), ("ī", ["in", "i"]),
    ]
    for end, repl in rules:
        if tok.endswith(end) and len(tok) > len(end) + 1:
            out += [tok[: -len(end)] + r for r in repl]
    return list(dict.fromkeys(out))


@lru_cache(maxsize=50000)
def lookup(word: str):
    """Return the dictionary stem if this word (or an ending variant) is an MW headword, else None."""
    for v in _ending_variants(word):
        if in_mw(v):
            return v
    return None


_JUNCTIONS = {"ā": [("a", "a"), ("ā", "a"), ("a", "ā"), ("ā", "ā")], "e": [("a", "i"), ("ā", "i"), ("a", "ī")],
              "o": [("a", "u"), ("ā", "u")], "ī": [("i", "i"), ("ī", "i"), ("i", "ī")],
              "ai": [("a", "e"), ("ā", "e")], "au": [("a", "o"), ("ā", "o")]}


NAME_SUFFIX_WORDS = {"āhvā", "āhva", "āhvaya", "āhvayā", "abhidhā", "abhidha", "ākhyā", "ākhya", "saṃjñā",
                     "saṃjña", "nāmnī", "nāmā", "nāman"}


def basic_form(tok: str) -> str:
    """Dictionary-like display form of a name as written in a verse (safe end-of-word sandhi repairs only)."""
    for end, rep in (("yapi", "ī"), ("vapi", "ū"), ("ḥ", ""), ("ṃ", ""), ("m", ""), ("ś", ""), ("ṣ", ""),
                     ("s", ""), ("r", ""), ("o", "a"), ("y", "ī"), ("v", "ū")):
        if tok.endswith(end) and len(tok) > len(end) + 2:
            return tok[: -len(end)] + rep
    return tok


@lru_cache(maxsize=20000)
def split_compound(word: str, max_parts: int = 3):
    """Split names that were run together by VOWEL sandhi (e.g. chinnodbhavāmṛtalatā -> chinnodbhavā + amṛtalatā).

    Only vowel junctions are tried: real compound names (nāga-kumārikā) are joined without vowel merging
    and must stay whole. Every part must be a Monier-Williams headword of >= 4 letters. Fewest parts wins.
    """
    if max_parts <= 0 or len(word) < 4:
        return None
    hit = lookup(word)
    if hit:
        return (word,)
    best = None
    for i in range(3, len(word) - 3):
        for j, pairs in _JUNCTIONS.items():
            if word[i:i + len(j)] != j:
                continue
            for a, b in pairs:
                left, right = word[:i] + a, b + word[i + len(j):]
                if len(left) < 4 or len(right) < 4 or right in NAME_SUFFIX_WORDS or not lookup(left):
                    continue
                rest = split_compound(right, max_parts - 1)
                if rest and (best is None or 1 + len(rest) < len(best)):
                    best = (left,) + rest
    return best


def normalise_name(tok: str):
    """-> (list_of_display_names, how) where how is 'mw' | 'split' | 'unknown'."""
    form = basic_form(tok)
    if lookup(tok) or lookup(form):
        return [form], "mw"
    parts = split_compound(form)
    if parts and len(parts) > 1:
        return list(parts), "split"
    return [form], "unknown"
