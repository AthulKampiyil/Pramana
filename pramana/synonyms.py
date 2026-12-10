"""Understand the question: which herb (by any of its names, in any script), which Medhya / form / property
concepts, and which conditions. Output a `Query` that retrieval uses.

Herb names come only from the data: the sheet (`dravyas`, `synonyms`), the Paryāya Finder candidates
(`data/synonym_candidates.xlsx`) and the everyday names in COMMON_NAMES (from HANDOFF §1).
The concept word lists map everyday words to the Sanskrit search vocabulary of HANDOFF §7; they are search
keys, not claims, and never appear in an answer.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache

from .graph import get_kb
from .textutil import dev_to_iast, fold, has_devanagari, nfc, words

SCOPE_HERB = "guduci"   # D1: the prototype answers about Guḍūcī only

# Everyday names (HANDOFF §1: "Guḍūcī (Tinospora cordifolia, Giloy)").
COMMON_NAMES = {"guduci": ["Giloy", "गिलोय", "Guduchi", "Tinospora cordifolia", "Tinospora"]}

# everyday word (folded prefix) -> Sanskrit search terms (HANDOFF §7)
MEDHYA_TERMS = ["medhya", "rasāyana", "āyuṣya", "vayaḥsthāpana", "balya", "hṛdya", "bhramahara",
                "valīpalitanāśana", "dhātukṛt", "dīpana"]
CONCEPTS = {
    "medhya": (["memor", "forget", "intellect", "intelligen", "cogni", "brain", "mind", "mental", "concentrat",
                "dementia", "recall", "learn", "medh", "smrt", "smrit", "budhi", "yaad", "dimag",
                "याद", "स्मृति", "बुद्धि", "दिमाग", "भूल", "मेधा", "मस्तिष्क"], MEDHYA_TERMS),
    "rasayana": (["ageing", "aging", "elder", "old age", "rejuven", "longev", "rasayan", "vayah", "youth",
                  "बुढ़ापा", "रसायन", "आयु"], ["rasāyana", "vayaḥsthāpana", "āyuṣya", "valīpalitanāśana"]),
    "form": (["form", "juice", "powder", "paste", "decoction", "preparation", "kalpana", "svarasa", "curna",
              "kalka", "kvatha", "satva", "extract", "रस", "चूर्ण", "स्वरस", "काढ़ा", "सत्व"],
             ["svarasa", "cūrṇa", "kalka", "kvātha", "satva", "kalpana"]),
    "vehicle": (["vehicle", "anupana", "honey", "ghee", "jaggery", "milk", "oil", "ginger",
                 "शहद", "घी", "गुड़", "दूध"], ["anupāna", "madhu", "ghṛta", "guḍa", "kṣīra", "sitā", "taila", "śuṇṭhī"]),
    "properties": (["propert", "qualit", "guna", "taste", "virya", "vipaka", "potency", "action",
                    "karma", "गुण", "धर्म", "स्वाद"], ["rasa", "guṇa", "vīrya", "vipāka", "karma"]),
    "why": (["why", "reason", "explain", "क्यों", "कारण"], ["kalpanāviśeṣa", "guṇāntara"]),
    "season": (["season", "monsoon", "winter", "summer", "spring", "autumn", "rtu", "ritu", "ऋतु", "मौसम", "सर्दी",
                "गर्मी", "बरसात"], ["ṛtu", "varṣā", "hemanta", "śiśira", "vasanta", "grīṣma", "śarad"]),
    "dose": (["dose", "dosage", "how much", "quantity", "how many", "grams", "kitna", "matra",
              "कितना", "मात्रा", "खुराक"], []),
}


@dataclass
class Query:
    text: str
    language: str = "en"
    iast: str = ""                                # question with Devanagari transliterated to IAST
    herbs: list[str] = field(default_factory=list)
    herb_names: list[str] = field(default_factory=list)   # every known name of the main herb (IAST)
    matched_names: list[str] = field(default_factory=list)
    concepts: list[str] = field(default_factory=list)
    terms: list[str] = field(default_factory=list)        # Sanskrit search terms
    conditions: list[str] = field(default_factory=list)
    herb_assumed: bool = False

    @property
    def herb(self) -> str:
        return self.herbs[0] if self.herbs else ""


@lru_cache(maxsize=1)
def name_table() -> dict[str, dict[str, str]]:
    """dravya_id -> {folded name: display name} from every data source we have."""
    kb = get_kb()
    table: dict[str, dict[str, str]] = {}
    for d in kb.dravyas():
        names = table.setdefault(d["dravya_id"], {})
        for n in [d["name_iast"], d["name_dev"], d.get("botanical_name", "")] + COMMON_NAMES.get(d["dravya_id"], []):
            _add(names, n)
        for r in kb.rows("synonyms", d["dravya_id"]):
            _add(names, r.get("synonym_iast", ""))
            _add(names, r.get("synonym_dev", ""))
    return table


@lru_cache(maxsize=1)
def _concept_words() -> set[str]:
    """Folded words that are concepts or properties, never herb names (medhyā is also 'medhya')."""
    out = {fold(t) for t in MEDHYA_TERMS}
    for _triggers, terms in CONCEPTS.values():
        out |= {fold(t) for t in terms}
    return out


@lru_cache(maxsize=1)
def candidate_names() -> dict[str, dict[str, str]]:
    """Unreviewed Paryāya Finder names: recognised only as an exact word, and never when the word is also a concept
    ("What is a medhya drug?" is not about Śaṅkhapuṣpī; "sitting" is not sitā) (review, 10 Dec 2026)."""
    kb = get_kb()
    table: dict[str, dict[str, str]] = {}
    blocked = _concept_words()
    for d in kb.dravyas():
        names = table.setdefault(d["dravya_id"], {})
        for r in kb.synonym_candidates(d["dravya_id"]):
            for n in (r.get("synonym_iast", ""), r.get("synonym_dev", "")):
                before = set(names)
                _add(names, n)
                for k in set(names) - before:
                    if k in blocked or len(k) < 4:
                        del names[k]
    return table


def _add(names: dict, n: str) -> None:
    n = nfc(n).strip()
    if not n:
        return
    iast = dev_to_iast(n) if has_devanagari(n) else n
    names.setdefault(fold(iast), iast)       # first spelling wins (the sheet's main IAST name)


def names_of(dravya_id: str) -> list[str]:
    """All IAST/Latin names of a herb (for retrieval), main name first."""
    t = name_table().get(dravya_id, {})
    c = candidate_names().get(dravya_id, {})     # unreviewed names still help the search find verses
    return list(dict.fromkeys(list(t.values()) + list(c.values())))


@lru_cache(maxsize=1)
def condition_table() -> dict[str, str]:
    kb = get_kb()
    out = {}
    for r in kb.rows("indications", SCOPE_HERB):
        c = r.get("condition", "")
        if c:
            out[fold(c)] = c
    return out


# Folded Sanskrit case endings after the name's last letter is dropped (ā-, ī-, a-stems), plus "-ādi" compounds
# (guḍūcyādi). A declined name ends in one of these; an English word that merely starts like a name does not
# ("vaccine", "vacant" are not Vacā) (review, 10 Dec 2026).
_ENDINGS = {"", "a", "am", "ah", "aya", "ayai", "ayah", "ayam", "ayoh", "abhyam", "abhih", "abhyah", "anam", "asu",
            "e", "ai", "au", "ena", "at", "asya", "an", "aih", "ebhyah", "esu", "ani", "ebhih",
            "i", "im", "ih", "ya", "yai", "yah", "yam", "yau", "yoh", "inam", "isu", "ibhih", "ibhyam", "ibhyah",
            "u", "um", "uh", "adi", "yadi", "adya", "yadya"}


def _stem_match(folded_word: str, folded_name: str) -> bool:
    """Exact, or a declined form of the name (guḍūcyāḥ ~ guḍūcī, amṛtāyāḥ ~ amṛtā)."""
    if folded_word == folded_name:
        return True
    if len(folded_name) < 4:
        return False
    stem = folded_name[:-1]
    return folded_word.startswith(stem) and folded_word[len(stem):] in _ENDINGS


_LETTER = r"\wऀ-ॿ"


@lru_cache(maxsize=None)
def _trigger_re(trigger: str) -> re.Pattern:
    """A concept trigger matches at the start of a word ("memor" in "memory", "याद" in "याददाश्त"), never inside
    one ("form" in "information", "action" in "interaction", "आयु" in "आयुर्वेद"). Triggers of one or two letters
    ("रस", juice) must be the whole word: "रस" is not "रसायन" (review, 10 Dec 2026)."""
    t = fold(trigger) if trigger.isascii() else nfc(trigger).lower()
    end = rf"(?![{_LETTER}])" if len(t) <= 2 else ""
    return re.compile(rf"(?<![{_LETTER}]){re.escape(t)}{end}")


def _plain(s: str) -> str:
    """Lower case without accents, but otherwise as spelled ("chinnā" -> "chinna", "China" -> "china")."""
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(c for c in s if not unicodedata.combining(c)).replace("ṁ", "m").replace("ḥ", "h")


def parse(question: str) -> Query:
    q = Query(text=question.strip())
    q.language = "hi" if has_devanagari(question) else "en"
    q.iast = dev_to_iast(question) if q.language == "hi" else nfc(question)
    toks = words(q.iast) + words(question)
    ftoks = [fold(t) for t in toks]
    fq = fold(q.iast) + " " + fold(question)

    # herbs: single words and two-word names (Tinospora cordifolia)
    bigrams = [a + " " + b for a, b in zip(ftoks, ftoks[1:])]
    for did, names in name_table().items():
        for fname, disp in names.items():
            cands = bigrams if " " in fname else ftoks
            if any(_stem_match(t, fname) for t in cands):
                if did not in q.herbs:
                    q.herbs.append(did)
                q.matched_names.append(disp)
    known = {fold(n) for n in q.matched_names}
    # unreviewed names must also match letter for letter (ignoring only accents): fold() maps "China" and "chinnā"
    # to the same key, and an English word must not turn a question into one about a herb (review, 10 Dec 2026)
    ptoks = [_plain(t) for t in toks]
    plain = set(ptoks) | {a + " " + b for a, b in zip(ptoks, ptoks[1:])}
    for did, names in candidate_names().items():
        for fname, disp in names.items():
            if fname not in known and (fname in bigrams if " " in fname else fname in ftoks) and _plain(disp) in plain:
                if did not in q.herbs:
                    q.herbs.append(did)
                q.matched_names.append(disp)
    if SCOPE_HERB in q.herbs:                       # shared names (amṛtā is also used for other plants)
        q.herbs.remove(SCOPE_HERB)
        q.herbs.insert(0, SCOPE_HERB)
    if not q.herbs:
        q.herbs, q.herb_assumed = [SCOPE_HERB], True
    q.herb_names = names_of(q.herb)

    raw = nfc(question).lower() + " " + q.iast.lower()
    raw = re.sub(r"आयुर्वेद\S*", " ", raw)     # "Ayurveda" is not āyu (life span)
    for concept, (triggers, terms) in CONCEPTS.items():
        if any(_trigger_re(t).search(fq if t.isascii() else raw) for t in triggers):
            q.concepts.append(concept)
            q.terms += terms
    for ft in ftoks:
        for fc, c in condition_table().items():
            if len(fc) >= 4 and _stem_match(ft, fc) and c not in q.conditions:
                q.conditions.append(c)
    # Sanskrit words typed in IAST (Āmavāta, svarasa) are search terms as they stand
    names = {fold(n) for n in q.matched_names}
    iast_words = [w for w in words(question) if not w.isascii() and not has_devanagari(w)
                  and len(w) > 3 and not any(_stem_match(fold(w), n) for n in names)]   # guḍūcyāḥ is the herb
    q.terms = list(dict.fromkeys(q.terms + q.conditions + iast_words))
    return q


def expand(text: str) -> list[str]:
    """Herb in `text` -> all its names (empty if no herb is named)."""
    q = parse(text)
    return [] if q.herb_assumed else q.herb_names

