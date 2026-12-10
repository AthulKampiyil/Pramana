"""Check every sentence of an answer against the evidence it cites.

    overlap  (always, CPU)  the sentence's content words must appear in the cited evidence
    llm      (GPU only)     AyurParam is also asked YES/NO; both must agree

AyurParam (2.9B) rarely writes [E#] tags (HPC test, 3 Dec 2026). A sentence without one is matched to the single
evidence item it overlaps most: at least SUPPORT_MIN of its content words AND at least MATCH_MIN_WORDS of them
must appear there. Such a source is labelled `cited_by="verifier"`, never presented as the model's own citation.
A sentence that matches nothing, or cites evidence that does not exist, is Unverified. Unverified sentences are
moved to their own labelled section, never deleted (decision D3).
"""
from __future__ import annotations

import re

from .prompts import fit_support_prompt
from .schema import Evidence, Sentence
from .textutil import CITE_ITEM, content_words, fold, folded_content, split_sentences, words

CITE = re.compile(rf"[\[(]\s*({CITE_ITEM}(?:\s*[,;]\s*{CITE_ITEM})*)\s*[\])]")
RANGE = re.compile(r"E(\d+)\s*[-–]\s*E?(\d+)")
NOT_FOUND = ("not found in the texts", "texts available to pramāṇa", "ग्रंथों में नहीं")
DOSE_WORDS = re.compile(r"\b(dose|dosage|parts?|pala|karṣa|karsa|māṣa|masa|tolā|gram|grams|mg|ml|yathāgni|yathābalam"
                        r"|मात्रा|ग्राम)\b|\d+\s*(?:g|mg|ml)\b", re.I)
SUPPORT_MIN = 0.5
MATCH_MIN_WORDS = 2      # a verifier-matched source needs 2+ shared content words ("kalka is medhya" is not enough)
IGNORE = {"gives", "says", "source", "sources", "guduci", "pramana", "e",
          # words that describe the source, not claims of their own ("The passage states that …")
          "passage", "passages", "text", "texts", "states", "stated", "state", "mentions", "mentioned", "according",
          "describes", "described", "evidence", "verse", "verses", "classical",
          # English names of the property kinds: "hot potency" claims vīrya uṣṇa through "hot", not "potency"
          "taste", "tastes", "potency", "quality", "qualities", "property", "properties", "effect", "effects",
          "post", "postdigestive", "action", "actions"}
# Word overlap cannot see meaning (HPC, 4 Dec 2026): "Powdering it would not be effective" matched a source that only
# lists "Yaṣṭīmadhu powder", and "medhya, but only when taken as juice" matched one that just lists juice. A sentence
# that adds a negation or restriction its evidence does not contain is a claim beyond the source: Unverified.
QUALIFIERS = re.compile(r"\b(not|no|never|cannot|can't|don't|doesn't|isn't|aren't|won't|shouldn't|without|only|"
                        r"ineffective|avoid|avoided|contraindicated|harmful|unsafe)\b|नहीं|केवल|सिर्फ़?", re.I)
# The model sometimes copies the evidence list back ("Caraka Saṃhitā Ci 1.3.30–31 | English: …"): not an answer.
ECHO = re.compile(r"\|\s*(English|Sanskrit)\s*:|^\s*Facts\s*:", re.I)


def _only_not_found(text: str) -> bool:
    """A "not found" sentence is accepted as it stands only if it says nothing else (review, 10 Dec 2026)."""
    rest = text.lower()
    for p in NOT_FOUND + ("this is", "the answer", "pramāṇa", "pramana"):
        rest = rest.replace(p, " ")
    return len(content_words(rest)) <= 2 and not _numbers(rest) and not CLAIM_WORDS.search(rest)


def citations(sentence: str) -> list[str]:
    """E-ids cited in a sentence; a range [E1-E3] counts as E1, E2, E3 (at most 20 ids, against typos)."""
    out = []
    for m in CITE.finditer(sentence):
        for x in re.split(r"[,;]", m.group(1)):
            x = x.strip()
            r = RANGE.fullmatch(x)
            if r and 0 < int(r.group(2)) - int(r.group(1)) < 20:
                out += [f"E{i}" for i in range(int(r.group(1)), int(r.group(2)) + 1)]
            else:
                out.append(x)
    return list(dict.fromkeys(out))


def strip_citations(sentence: str) -> str:
    return " ".join(CITE.sub("", sentence).split())


def _prefixes(words: set[str], n: int = 5) -> set[str]:
    return {w[:n] for w in words}


def overlap(sentence: str, evs: list[Evidence]) -> float:
    return overlap_hits(sentence, evs)[0]


TBD = re.compile(r"\(?\s*verse\s+no\.?\s*TBD\s*\)?", re.I)


def claim_text(sentence: str, evs: list[Evidence]) -> str:
    """The sentence without its citations and without the names / refs of the sources it mentions: "Caraka Saṃhitā
    Ci 1.3.30 says …" must not count the book's own name as support for the claim (review, 10 Dec 2026)."""
    t = TBD.sub(" ", strip_citations(sentence))
    for e in evs:
        for part in sorted({TBD.sub(" ", e.source_name).strip(), e.ref.strip()}, key=len, reverse=True):
            if len(part) > 1:
                t = re.sub(re.escape(part), " ", t, flags=re.I)
    return " ".join(t.split())


# English words a model uses for a Sanskrit term the evidence has (folded stems). Used only to MATCH a sentence to
# its evidence, never shown. Standard glossary equivalents, the same ones synonyms.CONCEPTS uses to read questions.
EQUIV = {
    "memor": "medhy", "intellect": "medhy", "intelligen": "medhy", "cogniti": "medhy", "mental": "medhy",
    "mind": "medhy", "rejuven": "rasayan", "longevit": "ayusy", "lifespan": "ayusy", "life": "ayus",
    "bitter": "tikt", "astringen": "kasay", "pungen": "katu", "sweet": "madhur", "sour": "aml", "salty": "lavan",
    "hot": "usn", "heating": "usn", "warm": "usn", "cold": "sit", "cooling": "sit", "heavy": "guru",
    "light": "laghu", "dry": "ruks", "unctuous": "snigdh", "oily": "snigdh",
    "juice": "svaras", "powder": "curn", "paste": "kalk", "decoction": "kvath", "extract": "satv",
    "honey": "madhu", "ghee": "ghrt", "milk": "ksir", "jaggery": "gud", "ginger": "sunth",
    "digesti": "agni", "appetis": "dipan", "heart": "hrdy", "strength": "baly", "complexion": "varny",
    "voice": "svary", "fever": "jvar", "binding": "samgrah",
}


def _equiv_hit(w: str, ev: set[str]) -> bool:
    for en, sk in EQUIV.items():
        if w.startswith(en):
            return any(x.startswith(sk) for x in ev)
    return False


def overlap_hits(sentence: str, evs: list[Evidence]) -> tuple[float, int]:
    """(share of the claim's content words found in the evidence text, number found). Source names and refs are
    removed from the sentence, not added to the evidence."""
    s = {w for w in folded_content(claim_text(sentence, evs)) if w not in IGNORE}
    if not s:
        return 0.0, 0
    ev = set()
    for e in evs:
        ev |= folded_content(e.all_text())
    evp = _prefixes(ev)
    hit = sum(1 for w in s if w in ev or w[:5] in evp or _equiv_hit(w, ev))
    return hit / len(s), hit


# Words that make a claim of their own (safety, efficacy, comparison, who may take it, how often): each must be in
# the cited evidence, or the sentence says more than its source.
CLAIM_WORDS = re.compile(r"\b(safe\w*|unsafe|cure[sd]?|curing|heal\w*|treat(s|ed|ment)?|prevent\w*|best|better|"
                         r"superior|strongest|most|guarantee\w*|prove[dn]|effective|pregnan\w*|children|child|"
                         r"kids?|infants?|elderly|daily|times|weeks?|months?|years?|adults?)\b", re.I)
NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
                "eight": "8", "nine": "9", "ten": "10", "twice": "2", "thrice": "3", "half": "½", "double": "2"}
_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _numbers(text: str) -> set[str]:
    t = text.translate(_DEV_DIGITS).lower()
    out = set(re.findall(r"\d+(?:\.\d+)?", t))
    out |= {v for k, v in NUMBER_WORDS.items() if re.search(rf"\b{k}\b", t)}
    return out


def added_claims(sentence: str, evs: list[Evidence]) -> list[str]:
    """Numbers and claim words in the sentence (outside source names / refs) that the evidence does not contain."""
    claim = claim_text(sentence, evs)
    ev = " ".join(e.all_text() for e in evs)
    extra = sorted(n for n in _numbers(claim) - _numbers(ev))
    evf = folded_content(ev)
    evp = _prefixes(evf)
    for m in CLAIM_WORDS.finditer(claim):
        w = fold(m.group(0))
        if w not in evf and w[:5] not in evp and m.group(0).lower() not in extra:
            extra.append(m.group(0).lower())
    return extra


def match_source(sentence: str, evidence: list[Evidence]) -> tuple[Evidence | None, float]:
    """The evidence item an untagged sentence comes from, or None when no item clearly supports it."""
    best, best_score = None, 0.0
    for e in evidence:
        score, hits = overlap_hits(sentence, [e])
        if hits >= MATCH_MIN_WORDS and score > best_score:
            best, best_score = e, score
    return (best, best_score) if best_score >= SUPPORT_MIN else (None, best_score)


def added_qualifiers(sentence: str, evs: list[Evidence]) -> list[str]:
    """Negation / restriction words in the sentence that the evidence does not use about the same thing: the word
    must occur in the evidence within a few words of one of the 3 content words that follow it in the sentence
    ("not medhya" is not licensed by "…medhya; it should not be taken with fish")."""
    claim = claim_text(sentence, evs)
    ev_words = [fold(w) for w in words(" ".join(e.all_text() for e in evs))]
    out = set()
    for m in QUALIFIERS.finditer(claim):
        q = m.group(0).strip().lower()
        after = [fold(w) for w in content_words(claim[m.end():])][:3]
        qf = fold(q)
        spots = [i for i, w in enumerate(ev_words) if w == qf]
        near = any(any(w[:5] == a[:5] for w in ev_words[max(0, i - 2):i + 7]) for i in spots for a in after)
        if not spots or (after and not near):
            out.add(q)
    return sorted(out)


def llm_budget(llm, max_new: int) -> int:
    """Prompt tokens allowed for a short reply of max_new tokens (verifier, safety classifier)."""
    from .config import get_settings
    s = get_settings()
    return min(s.max_prompt_tokens, s.context_tokens - max_new - 32)


def _llm_agrees(text: str, cited: list[Evidence], mode: str, llm, sent: Sentence) -> bool:
    """llm mode: AyurParam must also answer YES to "does the evidence support this?" (overlap mode: True)."""
    if mode != "llm" or llm is None:
        return True
    prompt = fit_support_prompt(text, cited, llm.count_tokens, llm_budget(llm, 5))
    ok = llm.generate(prompt, max_new_tokens=5).strip().upper().startswith("YES")
    sent.reason += f"; AyurParam check: {'yes' if ok else 'no'}"
    return ok


def check(answer_text: str, evidence: list[Evidence], mode: str = "overlap", llm=None) -> tuple[list[Sentence], list[Sentence]]:
    by_id = {e.eid: e for e in evidence}
    verified, unverified, seen = [], [], set()
    for raw in split_sentences(answer_text):
        cites = citations(raw)
        text = strip_citations(raw)
        if not text or text.lower() in seen:   # empty, or a repeated sentence (small models loop)
            continue
        seen.add(text.lower())
        sent = Sentence(text=text, citations=cites, dose_label=bool(DOSE_WORDS.search(text)))
        low = text.lower()
        if not cites and any(p in low for p in NOT_FOUND) and _only_not_found(text):
            sent.verified, sent.reason = True, "states that the texts do not cover this"
        elif ECHO.search(text):
            sent.reason = "copies the evidence list instead of answering"
        elif not cites:
            src, score = match_source(text, evidence)
            if src is None:
                sent.reason = "no citation, and no evidence item clearly supports it"
            else:
                sent.citations, sent.cited_by = [src.eid], "verifier"
                sent.reason = f"no citation from the model; source matched by the verifier (word overlap {score:.0%})"
                extra = added_qualifiers(text, [src]) + added_claims(text, [src])
                if extra:
                    sent.reason += f"; adds '{', '.join(extra)}', which the source does not say"
                sent.verified = not extra and _llm_agrees(text, [src], mode, llm, sent)
        elif any(c not in by_id for c in cites):
            sent.reason = "cites evidence that does not exist: " + ", ".join(c for c in cites if c not in by_id)
        else:
            cited = [by_id[c] for c in cites]
            score = overlap(text, cited)
            sent.cited_by = "model"
            sent.reason = f"word overlap {score:.0%}"
            extra = added_qualifiers(text, cited) + added_claims(text, cited)
            if extra:
                sent.reason += f"; adds '{', '.join(extra)}', which the source does not say"
            sent.verified = score >= SUPPORT_MIN and not extra and _llm_agrees(text, cited, mode, llm, sent)
        (verified if sent.verified else unverified).append(sent)
    return verified, unverified
