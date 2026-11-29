"""Check every sentence of an answer against the evidence it cites.

    overlap  (always, CPU)  the sentence's content words must appear in the cited evidence
    llm      (GPU only)     AyurParam is also asked YES/NO; both must agree

A sentence with no citation, or citing evidence that does not exist, is Unverified. Unverified sentences are
moved to their own labelled section, never deleted (decision D3).
"""
from __future__ import annotations

import re

from .prompts import fit_support_prompt
from .schema import Evidence, Sentence
from .textutil import fold, folded_content, split_sentences

CITE = re.compile(r"[\[(]\s*(E\d+(?:\s*[,;]\s*E\d+)*)\s*[\])]")
NOT_FOUND = ("not found in the texts", "texts available to pramāṇa", "ग्रंथों में नहीं")
DOSE_WORDS = re.compile(r"\b(dose|dosage|parts?|pala|karṣa|karsa|māṣa|masa|tolā|gram|grams|mg|ml|yathāgni|yathābalam"
                        r"|मात्रा|ग्राम)\b|\d+\s*(?:g|mg|ml)\b", re.I)
SUPPORT_MIN = 0.5
IGNORE = {"gives", "says", "source", "sources", "guduci", "pramana", "e"}


def citations(sentence: str) -> list[str]:
    out = []
    for m in CITE.finditer(sentence):
        out += [x.strip() for x in re.split(r"[,;]", m.group(1))]
    return list(dict.fromkeys(out))


def strip_citations(sentence: str) -> str:
    return " ".join(CITE.sub("", sentence).split())


def _prefixes(words: set[str], n: int = 5) -> set[str]:
    return {w[:n] for w in words}


def overlap(sentence: str, evs: list[Evidence]) -> float:
    s = {w for w in folded_content(strip_citations(sentence)) if w not in IGNORE}
    if not s:
        return 0.0
    ev = set()
    for e in evs:
        ev |= folded_content(e.all_text()) | {fold(e.source_name), fold(e.ref)}
        ev |= folded_content(e.source_name + " " + e.ref)
    evp = _prefixes(ev)
    hit = sum(1 for w in s if w in ev or w[:5] in evp)
    return hit / len(s)


def llm_budget(llm, max_new: int) -> int:
    """Prompt tokens allowed for a short reply of max_new tokens (verifier, safety classifier)."""
    from .config import get_settings
    s = get_settings()
    return min(s.max_prompt_tokens, s.context_tokens - max_new - 32)


def check(answer_text: str, evidence: list[Evidence], mode: str = "overlap", llm=None) -> tuple[list[Sentence], list[Sentence]]:
    by_id = {e.eid: e for e in evidence}
    verified, unverified = [], []
    for raw in split_sentences(answer_text):
        cites = citations(raw)
        text = strip_citations(raw)
        if not text:
            continue
        sent = Sentence(text=text, citations=cites, dose_label=bool(DOSE_WORDS.search(text)))
        low = text.lower()
        if not cites and any(p in low for p in NOT_FOUND):
            sent.verified, sent.reason = True, "states that the texts do not cover this"
        elif not cites:
            sent.reason = "no citation"
        elif any(c not in by_id for c in cites):
            sent.reason = "cites evidence that does not exist: " + ", ".join(c for c in cites if c not in by_id)
        else:
            cited = [by_id[c] for c in cites]
            score = overlap(text, cited)
            ok = score >= SUPPORT_MIN
            sent.reason = f"word overlap {score:.0%}"
            if ok and mode == "llm" and llm is not None:
                limit = llm_budget(llm, 5)
                prompt = fit_support_prompt(text, cited, llm.count_tokens, limit)
                reply = llm.generate(prompt, max_new_tokens=5).strip().upper()
                ok = reply.startswith("YES")
                sent.reason += f"; AyurParam check: {'yes' if ok else 'no'}"
            sent.verified = ok
        (verified if sent.verified else unverified).append(sent)
    return verified, unverified
