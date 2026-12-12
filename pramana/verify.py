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
# Devanagari words stay outside \b: a final vowel sign (मात्रा) is not a word character, so \b never matches after it
DOSE_WORDS = re.compile(r"\b(dose|dosage|parts?|pala|karṣa|karsa|māṣa|masa|tolā|gram|grams|mg|ml|yathāgni|yathābalam)\b"
                        r"|मात्रा|ग्राम|\d+\s*(?:g|mg|ml)\b", re.I)
SUPPORT_MIN = 0.5
PARTIAL_MIN = 0.25        # "partly supported": at least a quarter of its key words (and 2+) are in the cited source
MATCH_MIN_WORDS = 2      # a verifier-matched source needs 2+ shared content words ("kalka is medhya" is not enough)
IGNORE = {"gives", "says", "source", "sources", "guduci", "pramana", "e",
          # words that describe the source, not claims of their own ("The passage states that …")
          "passage", "passages", "text", "texts", "states", "stated", "state", "mentions", "mentioned", "according",
          "describes", "described", "evidence", "verse", "verses", "classical",
          # English names of the property kinds: "hot potency" claims vīrya uṣṇa through "hot", not "potency"
          "taste", "tastes", "potency", "quality", "qualities", "property", "properties", "effect", "effects",
          "post", "postdigestive", "action", "actions",
          # linking words that carry no claim of their own (12 Dec 2026: "called medhya because it improves memory"
          # failed only on "called" and "because")
          "because", "called", "known", "also", "therefore", "thus", "hence", "namely", "considered", "regarded"}
# compared with folded words ("described" folds to "descrbed"), so the list is folded the same way (review, 10 Dec 2026)
IGNORE = {fold(w) for w in IGNORE}
# Word overlap cannot see meaning (HPC, 4 Dec 2026): "Powdering it would not be effective" matched a source that only
# lists "Yaṣṭīmadhu powder", and "medhya, but only when taken as juice" matched one that just lists juice. A sentence
# that adds a negation or restriction its evidence does not contain is a claim beyond the source: Unverified.
QUALIFIERS = re.compile(r"\b(not|no|never|cannot|can't|don't|doesn't|isn't|aren't|won't|shouldn't|without|only|"
                        r"ineffective|avoid|avoided|contraindicated|harmful|unsafe|"
                        # weakening words and "non-toxic" (review 2, 12 Dec 2026: "unlikely to sharpen" was verified)
                        r"unlikely|hardly|rarely|seldom|neither|nor|non|stop)\b|नहीं|केवल|सिर्फ़?", re.I)
# The model sometimes copies the evidence list back ("Caraka Saṃhitā Ci 1.3.30–31 | English: …"): not an answer.
ECHO = re.compile(r"\|\s*(English|Sanskrit)\s*:|^\s*Facts\s*:", re.I)


def _only_not_found(text: str) -> bool:
    """A "not found" sentence is accepted as it stands only if it says nothing else (review, 10 Dec 2026)."""
    rest = text.lower()
    for p in NOT_FOUND + ("this is", "the answer", "pramāṇa", "pramana"):
        rest = rest.replace(p, " ")
    # "Not found in the texts; harmful." adds a warning of its own (review 2, 12 Dec 2026)
    return (len(content_words(rest)) <= 2 and not _numbers(rest) and not CLAIM_WORDS.search(rest)
            and not QUALIFIERS.search(_apostrophes(rest)))


def citations(sentence: str) -> list[str]:
    """E-ids cited in a sentence; a range [E1-E3] counts as E1, E2, E3 (at most 20 ids, against typos)."""
    out = []
    for m in CITE.finditer(sentence):
        for x in re.split(r"[,;]", m.group(1)):
            x = x.strip()
            r = RANGE.fullmatch(x)
            if r and 0 <= int(r.group(2)) - int(r.group(1)) < 20:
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


def _apostrophes(text: str) -> str:
    """Curly apostrophes as straight ones: "can’t" must meet the same negation check as "can't"."""
    return text.replace("\u2019", "'").replace("\u2018", "'").replace("\u02bc", "'")


TBD = re.compile(r"\(?\s*verse\s+no\.?\s*TBD\s*\)?", re.I)


def claim_text(sentence: str, evs: list[Evidence]) -> str:
    """The sentence without its citations and without the names / refs of the sources it mentions: "Caraka Saṃhitā
    Ci 1.3.30 says …" must not count the book's own name as support for the claim (review, 10 Dec 2026)."""
    t = TBD.sub(" ", _apostrophes(strip_citations(sentence)))
    for e in evs:
        name, ref = TBD.sub(" ", e.source_name).strip(), e.ref.strip()
        # a ref with no letters ("30") is removed only right after the source's name, never as a bare number
        parts = {name} | ({f"{name} {ref}"} if name and ref else set()) | ({ref} if re.search(r"[^\W\d_]", ref) else set())
        parts |= _name_variants(name)
        for part in sorted(parts, key=len, reverse=True):
            if len(part) > 1:
                # whole words only: a ref "30" must not hide the 30 of "300 g", nor "Ci 1.3" the start of "Ci 1.3.30"
                t = re.sub(rf"(?<![\w.]){re.escape(part)}(?![\w]|\.\d)", " ", t, flags=re.I)
    return " ".join(t.split())


def _name_variants(name: str) -> set[str]:
    """Shorter forms of a source name that models write (12 Dec 2026): "Bower Manuscript (Nāvanītaka etc.)" is also
    "Bower Manuscript (Nāvanītaka)", "Bower Manuscript" and "Nāvanītaka". Only parts of 2+ words or 6+ letters, so
    a short word that is also a claim is never removed."""
    out: set[str] = set()
    m = re.match(r"^(.*?)\s*\((.*)\)\s*$", name)
    if not m:
        return out
    base, inner = m.group(1).strip(), re.sub(r"\betc\.?", "", m.group(2)).strip(" ,.;")
    for part in (base, inner, f"{base} ({inner})" if inner else ""):
        if part and (len(part.split()) >= 2 or len(part) >= 6):
            out.add(part)
    return out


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
                         r"kids?|infants?|elderly|daily|times|weeks?|months?|years?|adults?|"
                         # review 2 (12 Dec 2026): a dose unit or a time of day is a dose even without a number
                         # ("take a teaspoon of the juice"), and a safety claim needs its source
                         r"teaspoons?|tablespoons?|spoon\w*|cups?|glass(?:es)?|capsules?|tablets?|pills?|drops?|"
                         r"pinch\w*|grams?|kg|mg|ml|morning|evening|night|bedtime|empty|"
                         r"toxic\w*|poison\w*|dangerous|risk\w*|side(?=[- ]effects?))\b", re.I)
NUMBER_WORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
                "eight": "8", "nine": "9", "ten": "10", "twice": "2", "thrice": "3", "half": "½", "double": "2",
                "eleven": "11", "twelve": "12", "fifteen": "15", "twenty": "20", "thirty": "30", "forty": "40",
                "fifty": "50", "hundred": "100", "thousand": "1000", "quarter": "¼", "dozen": "12", "triple": "3"}
FRACTIONS = re.compile(r"[½⅓⅔¼¾⅕⅙⅛]")
_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _numbers(text: str) -> set[str]:
    t = text.translate(_DEV_DIGITS).lower()
    out = set(re.findall(r"\d+(?:\.\d+)?", t)) | set(FRACTIONS.findall(t))
    # "one of the medhya rasāyanas", "one such": "one" here picks an item, it is not a quantity
    t = re.sub(r"\bone (of|such|another)\b", " ", t)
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
    must occur in the evidence a few words before the content word that follows it in the sentence, in one clause
    ("not medhya" is not licensed by "…medhya; it should not be taken with fish")."""
    claim = claim_text(sentence, evs)
    # "can't" is one word on both sides (words() would split it into "can" + "t", so it could never be found)
    # review 2 (12 Dec 2026): the qualifier must negate the same word in the evidence: the first content word after
    # it in the sentence must follow it in the same clause of the evidence. Before, "bitter, not sweet" licensed
    # "not bitter" (a word just before the "not"), and "light; do not store it" licensed "not light".
    ev_text = _apostrophes(" ".join(e.all_text() for e in evs)).replace("'", "")
    clauses = [[fold(w) for w in words(c)] for c in re.split(r"[,;:.!?।॥|()\[\]]", ev_text)]
    out = set()
    for m in QUALIFIERS.finditer(claim):
        q = m.group(0).strip().lower()
        after = [fold(w) for w in content_words(claim[m.end():])][:1]
        qf = fold(q.replace("'", ""))
        spots = [(c, i) for c in clauses for i, w in enumerate(c) if w == qf]
        near = any(w[:5] == a[:5] for c, i in spots for w in c[i + 1:i + 7] for a in after)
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


# ordinary words left out of the "not found" list shown to readers (they still count in the overlap score)
_PLAIN_WORDS = {"has", "have", "having", "had", "because", "but", "called", "meaning", "means", "known", "used", "helps",
                "makes"}


def match_detail(sentence: str, evs: list[Evidence], limit: int = 24) -> tuple[list[str], list[str]]:
    """(evidence words that match the sentence's claim words, as written in the evidence; the claim words that the
    evidence does not contain, as written in the sentence). Same matching rules as overlap_hits."""
    claim = [w for w in dict.fromkeys(content_words(claim_text(sentence, evs))) if fold(w) not in IGNORE]
    ev_tokens = list(dict.fromkeys(w for e in evs for w in content_words(e.all_text())))
    evf = {fold(t) for t in ev_tokens}
    evp = _prefixes(evf)
    found = {fold(w) for w in claim if fold(w) in evf or fold(w)[:5] in evp or _equiv_hit(fold(w), evf)}
    missing = [w for w in claim if fold(w) not in found and w not in _PLAIN_WORDS]
    pre = {w[:5] for w in found}
    matched = []
    for t in ev_tokens:
        ft = fold(t)
        if ft in IGNORE or len(ft) < 3:
            continue
        if ft in found or ft[:5] in pre or any(_equiv_hit(w, {ft}) for w in found):
            matched.append(t)
    return matched[:limit], missing[:limit]


def _quote(xs: list[str]) -> str:
    return ", ".join(f"'{x}'" for x in xs)


def _why_added(extra_q: list[str], extra_c: list[str], where: str) -> str:
    parts = []
    nums = [x for x in extra_c if any(ch.isdigit() for ch in x)]
    claims = [x for x in extra_c if x not in nums]
    if extra_q:
        parts.append(f"it adds {_quote(extra_q)}, which can change the meaning, and {where} does not say this")
    if nums:
        parts.append(f"it gives the number {_quote(nums)}, which is not in {where}")
    if claims:
        parts.append(f"it claims {_quote(claims)}, which {where} does not say")
    text = "; ".join(parts)
    return text[0].upper() + text[1:] + "."


def check(answer_text: str, evidence: list[Evidence], mode: str = "overlap", llm=None,
          seen: set[str] | None = None) -> tuple[list[Sentence], list[Sentence]]:
    """Verified and unverified sentences. `seen` (optional, shared between calls) drops repeated sentences when an
    answer is checked piece by piece (streaming)."""
    by_id = {e.eid: e for e in evidence}
    verified, unverified = [], []
    seen = set() if seen is None else seen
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
            sent.why = "Says that the texts do not cover this question."
        elif ECHO.search(text):
            sent.reason = "copies the evidence list instead of answering"
            sent.why = "The model copied the list of sources instead of answering."
        elif not cites:
            src, score = match_source(text, evidence)
            if src is None:
                sent.reason = "no citation, and no evidence item clearly supports it"
                _, sent.missing = match_detail(text, evidence)
                sent.why = ("No source passage contains enough of its words, so Pramāṇa cannot tell where it "
                            "comes from" + (f". Not found in the sources: {_quote(sent.missing[:6])}." if sent.missing else "."))
            else:
                sent.citations, sent.cited_by = [src.eid], "verifier"
                sent.reason = f"no citation from the model; source matched by the verifier (word overlap {score:.0%})"
                eq, ec = added_qualifiers(text, [src]), added_claims(text, [src])
                if eq or ec:
                    sent.reason += f"; adds '{', '.join(eq + ec)}', which the source does not say"
                sent.matched, sent.missing = match_detail(text, [src])
                sent.verified = not (eq or ec) and _llm_agrees(text, [src], mode, llm, sent)
                sent.why = (_why_added(eq, ec, src.eid) if eq or ec else
                            f"{score:.0%} of its key words are in {src.eid}." if sent.verified else
                            f"AyurParam's own check said {src.eid} does not support it.")
        elif any(c not in by_id for c in cites):
            bad = [c for c in cites if c not in by_id]
            sent.reason = "cites evidence that does not exist: " + ", ".join(bad)
            sent.why = f"It cites {', '.join(bad)}, which is not one of the sources the model was given."
        else:
            cited = [by_id[c] for c in cites]
            score = overlap(text, cited)
            sent.cited_by = "model"
            sent.reason = f"word overlap {score:.0%}"
            eq, ec = added_qualifiers(text, cited), added_claims(text, cited)
            if eq or ec:
                sent.reason += f"; adds '{', '.join(eq + ec)}', which the source does not say"
            sent.matched, sent.missing = match_detail(text, cited)
            sent.verified = score >= SUPPORT_MIN and not (eq or ec) and _llm_agrees(text, cited, mode, llm, sent)
            where = ", ".join(cites)
            if eq or ec:
                sent.why = _why_added(eq, ec, where)
            elif score < SUPPORT_MIN:
                sent.why = (f"Only {score:.0%} of its key words are in {where} (at least {SUPPORT_MIN:.0%} are needed)"
                            + (f". Not found there: {_quote(sent.missing[:6])}." if sent.missing else "."))
            elif sent.verified:
                sent.why = f"{score:.0%} of its key words are in {where}."
            else:
                sent.why = f"AyurParam's own check said {where} does not support it."
        _grade(sent, evidence, by_id)
        (verified if sent.verified else unverified).append(sent)
    return verified, unverified


def _grade(sent: Sentence, evidence: list[Evidence], by_id: dict[str, Evidence] | None = None) -> None:
    """Fill `support` and `overlap`. Partly supported = not verified, cites a real source that contains at least
    PARTIAL_MIN (and MATCH_MIN_WORDS) of its key words, and adds no number, dose, claim word or negation."""
    by_id = by_id if by_id is not None else {e.eid: e for e in evidence}
    cited = [by_id[c] for c in sent.citations if c in by_id]
    text = sent.text_en or sent.text
    score, hits = overlap_hits(text, cited) if cited else (0.0, 0)
    sent.overlap = round(score, 2)
    if sent.verified:
        sent.support = "verified"
    elif (cited and len(cited) == len(sent.citations) and score >= PARTIAL_MIN and hits >= MATCH_MIN_WORDS
          and not (added_qualifiers(text, cited) or added_claims(text, cited)) and not ECHO.search(text)):
        sent.support = "partial"
    else:
        sent.support = "unsupported"


def explain(sentences: list[Sentence], evidence: list[Evidence]) -> None:
    """Fill why / matched / missing for sentences saved before these fields existed (the demo-answer cache).
    The saved verdict is kept: the explanation is used only when a fresh check reaches the same verdict."""
    for s in sentences:
        if not s.support:
            _grade(s, evidence)
        if s.why:
            continue
        tagged = s.text_en or s.text
        if s.citations and s.cited_by == "model":
            tagged = f"{tagged} [{', '.join(s.citations)}]"
        v, u = check(tagged, evidence)
        fresh = (v + u)[:1]
        if fresh and fresh[0].verified == s.verified:
            s.why, s.matched, s.missing = fresh[0].why, fresh[0].matched, fresh[0].missing
        else:
            s.why = s.reason[:1].upper() + s.reason[1:] + "." if s.reason else ""
