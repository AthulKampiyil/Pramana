"""Gather the evidence for a question: knowledge-graph facts (grouped per verse) and verses from the text
index; remove duplicates; rank (verse-cited and reviewed first, then relevance); number them E1…En.
Also finds where the texts disagree (opposite guṇa / vīrya values from different sources)."""
from __future__ import annotations

import re
from collections import defaultdict

from pipeline.build_kb import GUNA_OPPOSITES, VIRYA_OPPOSITES

from . import terms as termdb
from .graph import STATUS_RANK, get_kb, weakest
from .index import get_embedder, get_index, ref_key
from .schema import Disagreement, Evidence
from .synonyms import Query
from .textutil import dev_to_iast, fold, folded_content, has_devanagari, iast_to_dev, nfc

TAB_FACT = {
    "properties": lambda r: f"{r['property_type']}: {r['value']}"
                            + (f" (part: {r['plant_part']})" if r.get("plant_part") else "")
                            + (f" (as {r['context_kalpana']})" if r.get("context_kalpana") else ""),
    "prescriptions": lambda r: "; ".join(x for x in [
        f"form (kalpanā): {r['kalpana']}" if r.get("kalpana") else "",
        f"vehicle (anupāna): {r['anupana']}" if r.get("anupana") else "",
        f"part: {r['plant_parts']}" if r.get("plant_parts") else "",
        f"for: {r['indications']}" if r.get("indications") else "",
        f"classical dose: {r['dose_note']}" if r.get("dose_note") else "",
        f"formulation: {r['formulation']}" if r.get("formulation") else ""] if x),
    "indications": lambda r: f"indication: {r['condition']}",
    "synonyms": lambda r: f"synonym: {r['synonym_iast']}",
}
TAB_CONCEPT = {"properties": {"properties", "medhya", "rasayana", "form"},
               "prescriptions": {"form", "vehicle", "medhya", "rasayana", "why", "dose"},
               "indications": {"medhya", "rasayana"}, "synonyms": set()}


def _fact_groups(q: Query) -> list[Evidence]:
    kb, names = get_kb(), get_kb().sources()
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for tab in ("prescriptions", "properties", "indications", "synonyms"):
        for r in kb.rows(tab, q.herb):
            if r.get("status") == "legacy_unsourced" or not r.get("source_id"):
                continue   # no source -> never used as evidence
            groups[(r["source_id"], r["verse_ref"])].append(r)
    out = []
    idx = None
    for (src, ref), rows in groups.items():
        dev = next((r.get("verse_dev", "") for r in rows if r.get("verse_dev")), "")
        iast = dev_to_iast(dev) if has_devanagari(dev) else dev
        if not dev and ref:
            # rows without verse text (the IKS import never copies it): the words of the same reference from the
            # local text index, which search() would otherwise drop as a duplicate of this fact (review, 12 Dec 2026)
            # Only when that verse names the herb: another edition may number its verses differently.
            idx = idx or get_index()
            doc = idx.lookup(src, ref) if idx else None
            # never e-Nighantu text (CCRAS, all rights reserved): fact passages end up in the committed demo cache
            if doc and doc.origin != "enighantu" and any(key in fold(doc.text) for key, _ in idx.name_keys(q.herb_names)):
                iast, dev = doc.text, iast_to_dev(doc.text)
        tr = next((r.get("translation", "") for r in rows if r.get("translation")), "")
        facts = list(dict.fromkeys(TAB_FACT[r["_tab"]](r) for r in rows))
        notes = list(dict.fromkeys(r.get("check_note", "") for r in rows if r.get("check_note")))
        ev = Evidence(eid="", kind="fact", source_id=src, source_name=names.get(src, src), ref=ref,
                      text_dev=dev, text_iast=iast, translation=tr,
                      facts=facts, status=weakest(r.get("status", "") for r in rows),
                      claim_ids=[r.get("claim_id") or r.get("rx_id") or r.get("ind_id") or r.get("syn_id") or r.get("id", "")
                                 for r in rows], note=" | ".join(notes))
        ev.score = _fact_score(ev, rows, q)
        out.append(ev)
    return out


def _fact_score(ev: Evidence, rows: list[dict], q: Query) -> float:
    s = 1.0
    tabs = {r["_tab"] for r in rows}
    s += sum(1.5 for t in tabs for c in q.concepts if c in TAB_CONCEPT.get(t, ()))
    hay = fold(" ".join(ev.facts) + " " + ev.translation + " " + ev.text_iast)
    s += sum(1.0 for t in q.terms if len(fold(t)) >= 4 and fold(t)[:-1] in hay)
    s += sum(2.0 for c in q.conditions if fold(c)[:-1] in hay)
    qwords = folded_content(q.text)
    s += 0.5 * len(qwords & folded_content(ev.english()))
    if "prescriptions" in tabs and ({"form", "medhya", "why"} & set(q.concepts)):
        s += 2.0
    if ev.text_dev or ev.text_iast:
        s += 0.5
    s -= 0.25 * STATUS_RANK.get(ev.status, 6) / 6
    return round(s, 3)


def specific_terms(q: Query) -> list[str]:
    """The question's own specific words (a disease such as Āmavāta, a Sanskrit term the user typed): not the broad
    concept vocabulary a word like "memory" expands to. They get their own search and a reserved evidence slot, so
    "Āmavāta compared with Medhya" is not drowned by the ten Medhya terms (review, 10 Dec 2026: Caraka Ci 16.63,
    the Āmavāta verse, was in the index but never reached the model)."""
    from .synonyms import _concept_words
    broad = _concept_words()
    return [t for t in q.terms if fold(t) not in broad and len(fold(t)) >= 4]


def _verse_hits(q: Query, k: int) -> list[Evidence]:
    idx = get_index()
    terms = q.terms or ["medhya", "rasāyana"]
    hits = idx.search(terms, herb_names=q.herb_names, k=k)
    focus = specific_terms(q)
    if focus:
        seen = {(d.source, d.ref) for d, _ in hits}
        from .index import find_inside_words
        top = [h for h in find_inside_words(idx, focus, q.herb_names) + idx.search(focus, herb_names=q.herb_names,
                                                                                    k=4)
               if (h[0].source, h[0].ref) not in seen]
        # only verses that really contain the specific word (BM25 can also match on the herb name alone)
        stems = [fold(t)[:-1] for t in focus]
        top = [(d, sc) for d, sc in top if any(st in fold(d.text) for st in stems)]
        hits = [(d, sc + 20.0) for d, sc in top[:2]] + [h for h in hits if (h[0].source, h[0].ref) not in
                                                         {(d.source, d.ref) for d, _ in top[:2]}]
    if "why" in q.concepts:
        # the reasoning ("a preparation changes the drug's properties") is general: it need not name the herb
        from .synonyms import CONCEPTS
        why = CONCEPTS["why"][1] + ["svarasa", "cūrṇa"]
        seen = {(d.source, d.ref) for d, _ in hits}
        extra = [h for h in idx.search(why, require_herb=False, origins={"commentary"}, k=4)
                 if (h[0].source, h[0].ref) not in seen]
        hits = [(d, sc + 20.0) for d, sc in extra[:2]] + hits   # keep them in the evidence
    names = get_kb().sources()
    return [Evidence(eid="", kind="verse", source_id=d.source, source_name=names.get(d.source, d.source),
                     ref=d.ref, text_iast=d.text, text_dev=iast_to_dev(d.text), status="text",
                     note="commentary (Āyurvedadīpikā)" if d.origin == "commentary" else f"from the {d.origin} text index",
                     score=round(s / 4, 3)) for d, s in hits]


def _rerank_embed(q: Query, evs: list[Evidence]) -> None:
    emb = get_embedder()
    if not emb:
        return
    with_en = [e for e in evs if e.english()]
    if not with_en:
        return
    import numpy as np
    qv = emb.encode([q.text], query=True)[0]
    vs = emb.encode([e.english() for e in with_en])
    for e, sim in zip(with_en, np.asarray(vs) @ qv):
        e.score = round(e.score + 3.0 * float(sim), 3)


def _same(a: Evidence, b: Evidence) -> bool:
    if a.source_id != b.source_id:
        return False
    if ref_key(a.ref) == ref_key(b.ref):
        return True
    # sheet "Ci 1.3.30–31" covers index "Ci 1.3.30" and "Ci 1.3.31" (and overlaps "Ci 1.3.31-32")
    ra, rb = _span(a.ref), _span(b.ref)
    return bool(ra and rb and ref_key(ra[0]) == ref_key(rb[0]) and ra[1] <= rb[2] and rb[1] <= ra[2])


def _dash(s: str) -> str:
    return s.replace("–", "-").replace("—", "-")


def _span(ref: str) -> tuple[str, int, int] | None:
    """"Ci 1.3.30–31" -> ("Ci 1.3", 30, 31); "Ci 1.3.30" -> ("Ci 1.3", 30, 30); anything else -> None."""
    try:
        parts = _dash(ref).split("-")
        if len(parts) > 2:
            return None
        head, first = parts[0].rsplit(".", 1)
        first = int(first)
        last = int(parts[1]) if len(parts) == 2 else first
        return (head, first, last) if first <= last else None
    except ValueError:
        return None


MIN_LETTERS = 20


def _letters(s: str) -> str:
    return re.sub(r"[^a-z]", "", fold(s))


def _same_words(a: Evidence, b: Evidence) -> bool:
    """The same verse under two numberings (the sheet's "Guḍūcyādi varga – Guḍūcī (verse no. TBD)" and GRETIL's
    "vargaprakaraṇa, guḍūcyādivarga 8"): a half-verse (pāda group between daṇḍas) of one, at least MIN_LETTERS
    letters long, appears in the other. Same source only (review, 12 Dec 2026)."""
    if a.source_id != b.source_id or not a.text_iast or not b.text_iast:
        return False
    la, lb = _letters(a.text_iast), _letters(b.text_iast)
    for x, y in ((a.text_iast, lb), (b.text_iast, la)):
        if any(len(p) >= MIN_LETTERS and p in y for p in map(_letters, re.split(r"\|+", x))):
            return True
    return False


def _reserved(q: Query, verses: list[Evidence]) -> int:
    """Verse slots kept free of facts: one for a "why" question when the best verse is a commentary passage, one for
    a specific term when a top verse really holds the word. Otherwise the slot went to a verse that only names the
    herb (review, 12 Dec 2026: "Is guduchi good for Dāha?" gave a commentary passage without the word)."""
    from .commentary import SOURCE_ID
    stems = [fold(t)[:-1] for t in specific_terms(q)]
    why = "why" in q.concepts
    n = 0
    for v in verses[:(1 if why else 0) + (1 if stems else 0)]:
        if stems and any(st in fold(v.text_iast) for st in stems):
            n += 1
        elif why and v.source_id == SOURCE_ID:
            n += 1
    return n


def facts_first() -> bool:
    """PRAMANA_FACTS_FIRST (default 1): knowledge-base passages before raw verses; 0 = the 10 Dec mix."""
    import os
    return os.environ.get("PRAMANA_FACTS_FIRST", "1").strip().lower() not in ("0", "false", "no", "off")


def search(q: Query, k: int = 8) -> list[Evidence]:
    facts = _fact_groups(q)
    verses = _verse_hits(q, k=k * 2)
    verses = [v for v in verses if not any(_same(f, v) or _same_words(f, v) for f in facts)]
    _rerank_embed(q, facts + verses)
    facts.sort(key=lambda e: (-e.score, STATUS_RANK.get(e.status, 6)))
    verses.sort(key=lambda e: -e.score)
    # one verse once: the sheet's "Ci 1.3.30–31" and the index's "Ci 1.3.30" are the same text (the better-ranked
    # one is kept; review, 10 Dec 2026)
    kept: list[Evidence] = []
    for v in verses:
        if not any(_same(x, v) for x in kept):
            kept.append(v)
    verses = kept
    if facts_first():
        # facts first (12 Dec 2026): sentences from knowledge-base passages were verified 30 of 80 times, from raw
        # Sanskrit verses (no English meaning) 1 of 43. Verses fill only the slots the facts leave, plus one for a
        # "why" question (the reasons are in commentaries, e.g. Cakrapāṇi on juice vs powder, not in facts) and one
        # when the question names a specific term (a disease, a Sanskrit word) that the facts may not cover.
        n_verse = min(len(verses), max(k - len(facts), _reserved(q, verses)))
    else:
        n_verse = min(len(verses), max(2, k // 3) + (1 if "why" in q.concepts else 0)
                      + (1 if specific_terms(q) else 0))   # room for verses
    evs = facts[:k - n_verse] + verses[:k - min(len(facts), k - n_verse)]
    for e in evs:
        e.terms = termdb.meanings(_terms_in(e))
    evs = evs[:k]
    for i, e in enumerate(evs, 1):
        e.eid = f"E{i}"
    return evs


TERM_FACTS = ("rasa", "guna", "virya", "vipaka", "karma", "dosha_karma", "form (kalpanā)", "vehicle (anupāna)")


def _terms_in(e: Evidence) -> list[str]:
    """Property, action and form values only: indication words are ambiguous in NAMASTE (kuṣṭha = disease or plant)."""
    out = []
    for f in e.facts:
        for part in f.split(";"):
            if ":" in part:
                kind, vals = part.split(":", 1)
                if kind.strip() in TERM_FACTS:
                    out += [x.strip() for x in vals.split("(")[0].split(",")]
    return list(dict.fromkeys(t for t in out if t))


def disagreements(q: Query) -> list[Disagreement]:
    """Opposite values for the same property from different sources (e.g. vīrya śīta vs uṣṇa)."""
    pairs = {("guna", a, b) for a, b in GUNA_OPPOSITES} | {("virya", a, b) for a, b in VIRYA_OPPOSITES}
    by: dict[tuple, set] = defaultdict(set)
    for r in get_kb().rows("properties", q.herb):
        if r.get("source_id") and r.get("property_type") in ("guna", "virya"):
            part = nfc(r.get("plant_part", "")) or "whole"
            # a value stated for a preparation ("guru as svarasa") is not the plant's value (review, 12 Dec 2026)
            if r.get("context_kalpana"):
                part += f"; as {nfc(r['context_kalpana'])}"
            by[(r["property_type"], part, nfc(r["value"]).strip())].add(r["source_id"])
    out = []
    for t, a, b in sorted(pairs):
        parts = {p for (tt, p, v) in by if tt == t and v in (a, b)}
        for part in sorted(parts):
            sa, sb = by.get((t, part, a), set()), by.get((t, part, b), set())
            if sa and sb:
                note = "" if part == "whole" else f"plant part: {part}".replace("plant part: whole; ", "")
                out.append(Disagreement(property_type=t, values={a: sorted(sa), b: sorted(sb)}, note=note))
    return out
