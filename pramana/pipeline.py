"""answer(question) -> Answer: the whole Pramāṇa flow (PLAN.md §3.1).

    safety.check_input -> synonyms.parse -> retrieve.search -> AyurParam answer -> verify.check
    -> (Hindi question: translate.to_hindi) -> safety cautions + dose labels + disclaimer

Hindi questions (PRAMANA_HINDI=translate, the default): the answer is written and verified in English, then each
sentence is translated; the verifier works on English words, so a Hindi answer could not be checked directly.

    python -m pramana.pipeline "Which form of Guḍūcī is used for memory?"
"""
from __future__ import annotations

import argparse
import json
import sys
import re
import time
from dataclasses import asdict

from . import retrieve, safety, synonyms, translate, verify
from .textutil import fold, has_devanagari
from .config import get_settings
from .graph import kb_status
from .llm import LLM, get_llm
from .prompts import SYSTEM, fit_answer_prompt, fit_question, plain_prompt
from .schema import Answer

NOT_FOUND_TEXT = "This is not found in the texts available to Pramāṇa."

# "Can my mother take it?", "Is it safe for me?": the texts cannot answer for a person, and AyurParam copied the
# evidence back when asked (10 Dec 2026). The model is asked what the texts say; the warnings answer the person.
PERSONAL = re.compile(r"\b(can|could|should|may|is it (ok|okay|safe|good)( for)?|am i|is (she|he))\b.{0,40}\b(i|me|my|she|"
                      r"he|her|him|we|they|mother|father|son|daughter|wife|husband|child|baby|mom|dad)\b"
                      r"|\b(i|my|me)\b.{0,60}\b(take|use|give|have|drink)\b|क्या (मैं|मेरी|मेरा|मेरे|वह)|ले सकत", re.I)
CONCEPT_EN = {"medhya": "memory and the mind (medhya)", "rasayana": "rejuvenation (rasāyana)",
              "form": "its forms (kalpanā)", "vehicle": "its vehicles (anupāna)",
              "properties": "its properties (rasa, guṇa, vīrya, vipāka, karma)", "season": "the seasons (ṛtu)",
              "why": "the reasons the texts give"}


# "The passage does not mention X": true of that one passage, misleading as an answer about the texts
SAYS_NOTHING = re.compile(r"^\s*(none\b|n/a\b)|\bnothing (is |was )?(said|mentioned|known|stated)|\bno information\b|"
                          r"\b(is|are|remains) unknown\b|\b(does not|doesn't|do not|don't|did not|is not|isn't|no)\b.{0,25}"
                          r"\b(mention|say|specify|state|describe|discuss|contain|provide|give|indicate)", re.I)


def passage_answer(question: str, evidence: list, llm, note: str = "", max_new_tokens: int = 70,
                   on_sentence=None, on_progress=None, should_stop=None) -> str:
    """One prompt per evidence item; keeps the first sentence of each reply, tagged with that item's E-id.
    on_progress(i, n) is called before passage i is read; on_sentence(tagged) for each kept sentence (streaming).
    should_stop() is checked before each passage: the visitor left, or the time limit is reached. The sentences
    written so far are kept."""
    from .prompts import passage_prompt
    from .textutil import split_sentences
    out = []
    for i, e in enumerate(evidence):
        if should_stop and should_stop():
            break
        if on_progress:
            on_progress(i, len(evidence))
        reply = llm.generate(passage_prompt(question, e, note), system=None, max_new_tokens=max_new_tokens)
        first = next(iter(split_sentences(reply.strip().splitlines()[0] if reply.strip() else "")), "").strip()
        if not first or SAYS_NOTHING.search(first) or "NONE" in re.findall(r"\w+", first.upper()):   # "NONE." too
            continue
        out.append(first.rstrip(".") + f". [{e.eid}]")
        if on_sentence:
            on_sentence(out[-1])
    return " ".join(out) if out else NOT_FOUND_TEXT


def _answer_seconds() -> float:
    import os
    try:
        return max(10.0, float(os.environ.get("PRAMANA_ANSWER_SECONDS", "150")))
    except ValueError:
        return 150.0


def model_question(question: str, q, llm, lang: str, translate_hi: bool) -> tuple[str, str]:
    """(the question AyurParam is asked, a note naming the herb). See Answer.model_question."""
    herb = q.herb_names[0] if q.herb_names else q.herb
    asked = question
    if PERSONAL.search(question) or (lang == "hi" and PERSONAL.search(q.iast)):
        about = ", ".join(CONCEPT_EN[c] for c in q.concepts if c in CONCEPT_EN) or "its uses"
        asked = f"What do the classical texts say about {herb} for {about}?"
    elif translate_hi:
        # built from what the parser understood, not translated by the model: asked to translate, AyurParam
        # answered the question instead (10 Dec 2026)
        about = [CONCEPT_EN[c] for c in q.concepts if c in CONCEPT_EN]
        if about:
            asked = f"What do the classical texts say about {herb}: {', '.join(about)}?"
    others = [n for n in dict.fromkeys(q.matched_names) if fold(n) != fold(herb)]
    note = f"Note: {', '.join(others)} {'is another name' if len(others) == 1 else 'are other names'} of {herb}." \
        if others and not q.herb_assumed else ""
    return asked, note


def answer(question: str, llm: LLM | None = None, include_plain: bool = False, verify_mode: str | None = None,
           top_k: int | None = None, evidence_only: bool = False, notice: str = "", on_event=None,
           cancel=None) -> Answer:
    """Answer a question. evidence_only: retrieve the passages and apply the safety checks, but generate nothing
    (used when no real model is available, so the mock's stitched text is never shown as an answer).
    on_event(kind, data) streams progress to the app: "start" (the answer so far: evidence, warnings, no
    sentences), "progress" ({done, total} passages read), "sentence" (one checked sentence, passages mode)."""
    emit = on_event or (lambda kind, data: None)
    s = get_settings()
    llm = llm or get_llm()
    mode = verify_mode or s.verify
    if mode == "llm" and llm.name == "mock":
        mode = "overlap"
    t = {}
    t0 = time.time()
    a = Answer(question=question.strip(), backend=llm.name, verify_mode=mode, disclaimer=safety.disclaimer(),
               facts_backend=kb_status()["backend"])

    from .textutil import fold, has_devanagari
    lang = "hi" if has_devanagari(question) else "en"
    a.disclaimer = safety.disclaimer(lang)
    # the model's own safety reading runs whenever a real model is loaded (safety._classify skips the mock)
    emergency, warnings = safety.check_input(question, llm, language=lang)
    t["safety_in"] = time.time() - t0
    if emergency:
        a.emergency, a.warnings = True, warnings
        t["total"] = time.time() - t0
        a.timings = {k: round(v, 3) for k, v in t.items()}
        return a

    q = synonyms.parse(question)
    a.language, a.herb, a.herb_assumed = q.language, q.herb, q.herb_assumed
    from .textutil import content_words
    if not content_words(question) or (q.herb_assumed and not (q.concepts or q.conditions or q.terms)):
        # nothing to search for (empty, punctuation, emoji) or a question about something else: say so plainly
        # instead of answering about Guḍūcī anyway (review, 10 Dec 2026)
        a.raw_answer, a.not_found = NOT_FOUND_TEXT, True
        a.verified, a.unverified = verify.check(NOT_FOUND_TEXT, [], mode="overlap")
        a.warnings = warnings
        t["total"] = time.time() - t0
        a.timings = {k: round(v, 3) for k, v in t.items()}
        return a
    translate_hi = q.language == "hi" and s.hindi != "direct"
    if q.language == "hi":
        a.hindi_mode = "translate" if translate_hi else "direct"
    answer_language = "en" if translate_hi else q.language
    t1 = time.time()
    k = top_k or s.top_k
    if s.evidence_style == "compact":   # retrieve only k items, so the retriever's fact/verse mix still applies
        k = min(k, s.compact_k)
    evidence = retrieve.search(q, k=k)
    a.disagreements = retrieve.disagreements(q)
    t["retrieve"] = time.time() - t1

    # fit AyurParam's context: shorten, then drop the lowest-ranked evidence. Only what the model saw is kept,
    # so every E-id shown can be cited and checked; the dropped E-ids are recorded in a.budget.
    prompt = ""
    if evidence:
        asked, note = (question, "") if evidence_only else model_question(question, q, llm, lang, translate_hi)
        if asked != question:
            a.model_question = asked
        count = lambda p: llm.count_tokens(p, system=SYSTEM)  # noqa: E731
        prompt, evidence, a.budget = fit_answer_prompt(asked, evidence, answer_language, count, s.prompt_budget,
                                                       s.evidence_style, s.compact_k, s.compact_chars, note)
        a.budget["exact"] = llm.exact_tokens
    a.evidence = evidence

    pops = [w.group for w in warnings if w.group]
    a.warnings = warnings + safety.gaps(q.concepts, a.evidence, lang) + safety.cautions(q.herb, pops)

    if evidence_only:
        a.evidence_only, a.notice, a.backend = True, notice, "none"
        a.not_found = not a.evidence
        if a.not_found:
            a.raw_answer = NOT_FOUND_TEXT
            a.verified, a.unverified = verify.check(NOT_FOUND_TEXT, [], mode="overlap")
        t["total"] = time.time() - t0
        a.timings = {k: round(v, 3) for k, v in t.items()}
        return a

    emit("start", a.to_dict())
    t2 = time.time()
    checked, t_check = None, [0.0]
    if not a.evidence:
        a.raw_answer = NOT_FOUND_TEXT
    elif s.answer_mode == "passages":
        # each sentence is checked as soon as AyurParam writes it, so the app can show it at once
        checked, seen = ([], []), set()

        def on_sentence(tagged: str) -> None:
            tc = time.time()
            v, u = verify.check(tagged, a.evidence, mode=mode, llm=llm, seen=seen)
            t_check[0] += time.time() - tc
            checked[0].extend(v)
            checked[1].extend(u)
            for x in v + u:
                emit("sentence", asdict(x))

        # PRAMANA_ANSWER_SECONDS: a slow worker must not hold the GPU for minutes; cancel(): the visitor left
        limit = _answer_seconds()
        stopped = []

        def should_stop() -> bool:
            if cancel is not None and cancel():
                stopped.append("cancelled")
            elif time.time() - t2 > limit:
                stopped.append("time")
            return bool(stopped)

        a.raw_answer = passage_answer(asked, a.evidence, llm, note, on_sentence=on_sentence,
                                      on_progress=lambda i, n: emit("progress", {"done": i, "total": n}),
                                      should_stop=should_stop)
        if stopped and stopped[0] == "time":
            a.notice = (f"AyurParam reached the {limit:.0f}-second limit, so not every source passage was read. "
                        "The sentences shown were checked as usual.")
        if not (checked[0] or checked[1]):   # nothing kept: the answer is the "not found" sentence
            checked = None
    else:
        a.raw_answer = llm.generate(prompt, system=SYSTEM)
    t["generate"] = time.time() - t2 - t_check[0]

    t3 = time.time()
    if checked:
        a.verified, a.unverified = checked
    else:
        a.verified, a.unverified = verify.check(a.raw_answer, a.evidence, mode=mode, llm=llm)
    a.not_found = not a.evidence or (not any(x.citations for x in a.verified) and
                                     any("not found" in x.text.lower() for x in a.verified))
    t["verify"] = time.time() - t3 + t_check[0]

    if translate_hi:   # a "not found" sentence gets fixed Hindi wording, without a model call
        t5 = time.time()
        translate.to_hindi(a.verified + a.unverified, llm, s.max_new_tokens)
        t["translate"] = time.time() - t5

    if include_plain:
        t4 = time.time()
        a.plain_answer = llm.generate(fit_question(plain_prompt, question, llm.count_tokens, s.prompt_budget))
        t["plain"] = time.time() - t4
    t["total"] = time.time() - t0
    a.timings = {k: round(v, 3) for k, v in t.items()}
    return a


WARMUP_QUESTION = "Which form of Guḍūcī is used for memory?"


def warm_up() -> float:
    """Load everything the first question would otherwise pay for: the verse index, the facts backend, the
    synonym tables and the retriever's lazy caches. Uses the mock backend, so it never loads or calls the model.
    Returns the seconds taken (0 if something failed: a cold first answer is slower, not wrong)."""
    from .graph import get_kb
    from .index import get_index
    from .llm import MockLLM
    t0 = time.time()
    try:
        get_index()
        get_kb()
        answer(WARMUP_QUESTION, llm=MockLLM(), verify_mode="overlap")
    except Exception as e:  # noqa: BLE001
        print(f"[pramana] warm-up skipped ({e})", flush=True)
        return 0.0
    return round(time.time() - t0, 2)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("question")
    ap.add_argument("--plain", action="store_true", help="also ask plain AyurParam (no retrieval)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = answer(a.question, include_plain=a.plain)
    if a.json:
        print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
        return
    for w in res.warnings:
        print(f"! {w.title}: {w.text}" + (f" [{w.source}]" if w.source else ""))
    print("\nVerified:")
    for x in res.verified:
        print(f"  {x.text} {x.citations}")
    print("Unverified:")
    for x in res.unverified:
        print(f"  {x.text} {x.citations} ({x.reason})")
    print("\nEvidence:")
    for e in res.evidence:
        print(f"  {e.eid} {e.source_name} {e.ref} [{e.status}] {'; '.join(e.facts)[:100]}")
    if res.budget:
        b = res.budget
        print(f"\nPrompt: {b['prompt_tokens']} / {b['limit']} tokens ({'exact' if b.get('exact') else 'estimated'}); "
              f"evidence {b['evidence_kept']}/{b['evidence_in']}"
              + (f", dropped {', '.join(b['dropped'])}" if b["dropped"] else "")
              + (", shortened" if b["shortened"] else "") + f", {b.get('style', 'full')} evidence")
    print("\n" + res.disclaimer, f"\n{res.timings}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
