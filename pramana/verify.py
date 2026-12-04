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
from .textutil import CITE_ITEM, fold, folded_content, split_sentences

CITE = re.compile(rf"[\[(]\s*({CITE_ITEM}(?:\s*[,;]\s*{CITE_ITEM})*)\s*[\])]")
RANGE = re.compile(r"E(\d+)\s*[-–]\s*E?(\d+)")
NOT_FOUND = ("not found in the texts", "texts available to pramāṇa", "ग्रंथों में नहीं")
DOSE_WORDS = re.compile(r"\b(dose|dosage|parts?|pala|karṣa|karsa|māṣa|masa|tolā|gram|grams|mg|ml|yathāgni|yathābalam"
                        r"|मात्रा|ग्राम)\b|\d+\s*(?:g|mg|ml)\b", re.I)
SUPPORT_MIN = 0.5
MATCH_MIN_WORDS = 2      # a verifier-matched source needs 2+ shared content words ("kalka is medhya" is not enough)
IGNORE = {"gives", "says", "source", "sources", "guduci", "pramana", "e"}
# Word overlap cannot see meaning (HPC, 4 Dec 2026): "Powdering it would not be effective" matched a source that only
# lists "Yaṣṭīmadhu powder", and "medhya, but only when taken as juice" matched one that just lists juice. A sentence
# that adds a negation or restriction its evidence does not contain is a claim beyond the source: Unverified.
QUALIFIERS = re.compile(r"\b(not|no|never|cannot|can't|don't|doesn't|isn't|aren't|won't|shouldn't|without|only|"
                        r"ineffective|avoid|avoided|contraindicated|harmful|unsafe)\b|नहीं|केवल|सिर्फ़?", re.I)
# The model sometimes copies the evidence list back ("Caraka Saṃhitā Ci 1.3.30–31 | English: …"): not an answer.
ECHO = re.compile(r"\|\s*(English|Sanskrit)\s*:|^\s*Facts\s*:", re.I)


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


def overlap_hits(sentence: str, evs: list[Evidence]) -> tuple[float, int]:
    """(share of the sentence's content words found in the evidence, number found)."""
    s = {w for w in folded_content(strip_citations(sentence)) if w not in IGNORE}
    if not s:
        return 0.0, 0
    ev = set()
    for e in evs:
        ev |= folded_content(e.all_text()) | {fold(e.source_name), fold(e.ref)}
        ev |= folded_content(e.source_name + " " + e.ref)
    evp = _prefixes(ev)
    hit = sum(1 for w in s if w in ev or w[:5] in evp)
    return hit / len(s), hit


def match_source(sentence: str, evidence: list[Evidence]) -> tuple[Evidence | None, float]:
    """The evidence item an untagged sentence comes from, or None when no item clearly supports it."""
    best, best_score = None, 0.0
    for e in evidence:
        score, hits = overlap_hits(sentence, [e])
        if hits >= MATCH_MIN_WORDS and score > best_score:
            best, best_score = e, score
    return (best, best_score) if best_score >= SUPPORT_MIN else (None, best_score)


def added_qualifiers(sentence: str, evs: list[Evidence]) -> list[str]:
    """Negation / restriction words in the sentence that none of the evidence contains."""
    ev = " ".join(e.all_text() for e in evs).lower()
    found = {m.group(0).strip().lower() for m in QUALIFIERS.finditer(sentence)}
    return sorted(w for w in found if not re.search(rf"(?<!\w){re.escape(w)}(?!\w)", ev))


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
        if not cites and any(p in low for p in NOT_FOUND):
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
                extra = added_qualifiers(text, [src])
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
            extra = added_qualifiers(text, cited)
            if extra:
                sent.reason += f"; adds '{', '.join(extra)}', which the source does not say"
            sent.verified = score >= SUPPORT_MIN and not extra and _llm_agrees(text, cited, mode, llm, sent)
        (verified if sent.verified else unverified).append(sent)
    return verified, unverified
