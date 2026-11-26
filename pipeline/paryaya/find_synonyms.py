"""Paryāya Finder – collect candidate synonyms of each herb from open Sanskrit texts, with evidence.

    python -m pipeline.paryaya.find_synonyms                 # the 4 core herbs
    python -m pipeline.paryaya.find_synonyms --all           # + Brāhmī, Vacā
    python -m pipeline.paryaya.find_synonyms --herb guduci

Output: data/synonym_candidates.xlsx  (sheets: README, candidates, entries, paste_into_synonyms_tab)

How it works
  1. Find every verse in Rājanighaṇṭu (RN), Aṣṭāṅganighaṇṭu (AN), Bhāvaprakāśa (BPN, partial) and
     Amarakośa (AK) that contains a known name of the herb (the "seeds").
  2. Grow the verse into the full synonym ENTRY (neighbouring name-list verses, up to the verse that
     states the number of names or the first verse that describes properties).
  3. The first name of the entry is its HEADWORD. If the headword is our herb -> it is the herb's own
     entry. If not -> our herb's name is being used for ANOTHER plant (shared name / identity problem).
  4. Split the entry into names (undo sandhi, split run-together names using the Monier-Williams word list).
  5. Evidence per name: which entries list it, does the stated count match, is it a known MW word, does MW
     give it the same plant as the entry's other names, is it also a name of other plants (RN homonym
     chapters 23-25 and other entries).
  6. Confidence high / medium / low. Experts only need to look at medium / low / flagged rows.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from . import sanskrit as sk
from .corpus import Verse, load_all
from .sources import ensure

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "synonym_candidates.xlsx"

SEEDS = {
    "guduci": ["guḍūcī", "amṛtā", "guḍūcikā"],
    "mandukaparni": ["maṇḍūkaparṇī", "maṇḍūkī"],
    "shankhapushpi": ["śaṅkhapuṣpī"],
    "yashtimadhu": ["yaṣṭīmadhu", "yaṣṭimadhu", "madhuka", "yaṣṭimadhuka", "yaṣṭīmadhuka", "madhuyaṣṭi",
                    "madhuyaṣṭikā", "yaṣṭī"],
}
OPTIONAL_SEEDS = {"brahmi": ["brāhmī"], "vaca": ["vacā"]}
# The herb's MAIN name(s): an entry is the herb's own only if it STARTS with one of these
# (other seeds such as amṛtā are also names of other plants – harītakī, āmalakī …).
PRIMARY = {"guduci": ["guḍūcī"], "mandukaparni": ["maṇḍūkaparṇī"], "shankhapushpi": ["śaṅkhapuṣpī"],
           "yashtimadhu": ["yaṣṭīmadhu", "yaṣṭimadhu", "yaṣṭīmadhuka", "yaṣṭimadhuka", "madhuka", "yaṣṭī"],
           "brahmi": ["brāhmī"], "vaca": ["vacā"]}
SOURCE_NAMES = {"RN": "Rājanighaṇṭu", "AN": "Aṣṭāṅganighaṇṭu", "BPN": "Bhāvaprakāśa (partial)", "AK": "Amarakośa"}
HOMONYM_CHAPTERS = ("rajni_23.", "rajni_24.", "rajni_25.")  # RN anekārtha (words with several meanings)


@dataclass
class Entry:
    source: str
    verses: list
    head: str = ""
    head_surface: str = ""
    own: bool = False
    names: list = field(default_factory=list)          # (name, how, is_variety, surface)
    count: int | None = None
    count_phrase: str = ""

    @property
    def refs(self):
        return f"{self.verses[0].ref} – {self.verses[-1].ref}" if len(self.verses) > 1 else self.verses[0].ref

    @property
    def text(self):
        return " // ".join(v.text for v in self.verses)


def seed_stems(seeds):
    out = set()
    for s in seeds:
        out.add(s)
        hit = sk.lookup(s)
        if hit:
            out.add(hit)
    return out


def seed_keys(seeds):
    """Comparison keys. Long names match loosely (sandhi variants); short names (<5 letters key) only exactly."""
    out = set()
    for s in seeds:
        k = sk.key(s)
        out.add(k if len(k) >= 5 else "=" + s)
    return out


def tok_key_in(t: str, keys: set) -> bool:
    if sk.key(t) in keys and len(sk.key(t)) >= 5:
        return True
    return "=" + sk.basic_form(t) in keys or "=" + t in keys


def name_tokens(v: Verse) -> list[str]:
    """Tokens of a verse that could be names (particles, variety markers, property words removed)."""
    return [t for t in sk.tokens(v.text)
            if t not in sk.PARTICLES and t not in sk.VARIETY_MARKERS and not sk.is_property_token(t) and len(t) >= 3]


def token_matches(t: str, keys: set) -> bool:
    if tok_key_in(t, keys):
        return True
    parts = sk.split_compound(t)
    return bool(parts and len(parts) > 1 and any(tok_key_in(x, keys) for x in parts))


def starts_with_seed(v: Verse, keys: set) -> bool:
    first = name_tokens(v)[:1]
    return bool(first) and tok_key_in(first[0], keys)


def contains_seed(v: Verse, keys: set) -> bool:
    return any(token_matches(t, keys) for t in name_tokens(v))


def is_name_verse(v: Verse) -> bool:
    return not sk.is_property_verse(v.text)


def is_count_verse(v: Verse) -> bool:
    return bool(sk.stated_count(v.text)[1])


def rn_chapter(ref: str):
    try:
        return int(ref.split("_")[1].split(".")[0])
    except (IndexError, ValueError):
        return None


RN_PLANT_CHAPTERS = range(3, 13)   # Rājanighaṇṭu vargas 3-12 describe plants


def entry_bounds(verses: list[Verse], i: int, keys: set):
    """Return (start, end) of the synonym entry that contains verse i, or None."""
    v = verses[i]
    same = lambda j: verses[j].section == v.section  # noqa: E731
    if is_count_verse(v) and not starts_with_seed(v, keys):
        start = i                                    # "ity eṣā X … N names": entry is the verses before
        while start > 0 and same(start - 1) and is_name_verse(verses[start - 1]) \
                and not is_count_verse(verses[start - 1]) and i - start < 3:
            start -= 1
    elif starts_with_seed(v, keys):
        start = i
    else:                                            # seed in the middle: part of an entry starting earlier?
        start = i
        while start > 0 and same(start - 1) and is_name_verse(verses[start - 1]) \
                and not is_count_verse(verses[start - 1]) and i - start < 2:
            start -= 1
    end = start
    while not is_count_verse(verses[end]) and end + 1 < len(verses) and same(end + 1) \
            and is_name_verse(verses[end + 1]) and end - start < 4:
        end += 1
    return start, max(end, i)


def extract_names(entry: Entry):
    names, variety = [], False
    for v in entry.verses:
        count, phrase = sk.stated_count(v.text)
        if phrase:
            entry.count, entry.count_phrase = count, phrase
        toks = sk.tokens(v.text)
        if phrase:  # only the words before "ity …" / the count word are names
            cut = len(toks)
            for k, t in enumerate(toks):
                if t in ("ity", "iti", "ittham") or t == phrase:
                    cut = k
                    break
            toks = toks[:cut]
        for t in toks:
            if t in sk.VARIETY_MARKERS:
                variety = True
                continue
            if (t in sk.PARTICLES or t in sk.JOINED_PARTICLES or t.startswith("bhavet") or sk.is_action_token(t)
                    or len(t) < 3 or (phrase and t.endswith(("or", "oḥ")))):   # dual genitive in count verse
                continue
            found, how = sk.normalise_name(t)
            for n in found:
                if n not in sk.PARTICLES and len(n) >= 3:
                    names.append((n, how, variety, t))
    seen, uniq = set(), []
    for n in names:
        if n[0] not in seen:
            seen.add(n[0])
            uniq.append(n)
    entry.names = uniq
    entry.head = uniq[0][0] if uniq else ""
    entry.head_surface = uniq[0][3] if uniq else ""


def confirmed_by_property_verse(verses, end, keys) -> bool:
    """Nighaṇṭu entries are followed by a property verse that names the herb (e.g. 'śaṅkhapuṣpī himā tiktā …')."""
    for v in verses[end + 1:end + 3]:
        if sk.is_property_verse(v.text):
            return any(tok_key_in(t, keys) for t in sk.tokens(v.text)[:4])
    return False


def find_entries(corpus, keys, primary_keys):
    entries = []
    for src, verses in corpus.items():
        done = set()
        for i, v in enumerate(verses):
            if src == "RN" and rn_chapter(v.ref) not in RN_PLANT_CHAPTERS:
                continue
            if src == "AK" and not v.ref.startswith("2.4."):   # Amarakośa: only the plant chapter (vanauṣadhivarga)
                continue
            if i in done or not is_name_verse(v) or not contains_seed(v, keys):
                continue
            if src == "AK":
                j = i + 1 if i + 1 < len(verses) and verses[i + 1].section == v.section else i
                start, end = i, j                  # Amarakośa: set boundaries are not marked in the text
                own = any(tok_key_in(t, primary_keys) for t in name_tokens(v))
            else:
                start, end = entry_bounds(verses, i, keys)
                own = starts_with_seed(verses[start], primary_keys) and (
                    src == "AN" or confirmed_by_property_verse(verses, end, keys))
                if not own and start == i and starts_with_seed(v, keys):
                    # starts with one of our names but is NOT our herb's entry -> find that entry's real start
                    s0 = i
                    while s0 > 0 and verses[s0 - 1].section == v.section and is_name_verse(verses[s0 - 1]) \
                            and not is_count_verse(verses[s0 - 1]) and i - s0 < 2:
                        s0 -= 1
                    start = s0
            block = verses[start:end + 1]
            if any(b.index in done for b in block):
                continue
            done |= {b.index for b in block}
            e = Entry(src, block)
            extract_names(e)
            e.own = own
            if src != "AK" and not own:
                for nv in verses[end + 1:end + 3]:          # "brāhmī himā kaṣāyā …" names the entry's plant
                    if sk.is_property_verse(nv.text):
                        first = name_tokens(nv)[:1] or sk.tokens(nv.text)[:1]
                        if first:
                            e.head = sk.basic_form(first[0])
                        break
            if src == "AK" and len(block) > 1:            # names from the following half-verse: weaker
                second = set(sk.tokens(block[1].text))
                e.names = [(n, "ak_next" if (surf in second and how != "unknown") else how, var, surf)
                           for n, how, var, surf in e.names]
            if e.names:
                entries.append(e)
    return entries


def homonym_refs(corpus, name):
    hits, k = [], sk.key(name)
    for v in corpus["RN"]:
        if v.ref.startswith(HOMONYM_CHAPTERS) and k in {sk.key(t) for t in sk.tokens(v.text)}:
            hits.append(f"{v.ref}: {v.text}")
    return hits


def run(herbs: dict, corpus) -> dict:
    cand_rows, entry_rows, summary_rows = [], [], []
    for herb, seeds in herbs.items():
        keys = seed_keys(seeds)
        entries = find_entries(corpus, keys, seed_keys(PRIMARY.get(herb, seeds[:1])))
        own = [e for e in entries if e.own]
        other = [e for e in entries if not e.own]

        evidence = defaultdict(lambda: {"refs": [], "sources": set(), "how": set(), "variety": False,
                                        "count_ok": [], "surface": set(), "texts": []})
        for e in own:
            n_found = len([n for n in e.names if not (n[2] and n[3].endswith(("āhvā", "saṃjñikā", "saṃjñakā", "āhvayā")))])
            count_ok = None if e.count is None else (e.count == n_found)
            entry_rows.append({
                "dravya_id": herb, "source": e.source, "refs": e.refs, "headword": e.head,
                "relation": "OWN ENTRY" if e.source != "AK" else "Amarakośa set with the main name (boundary uncertain)", "stated_count": e.count if e.count else (e.count_phrase or ""),
                "names_found": n_found, "count_check": {None: "n/a", True: "OK", False: "MISMATCH"}[count_ok],
                "names": ", ".join(n[0] for n in e.names), "verse_text": e.text})
            for n, how, var, surf in e.names:
                ev = evidence[n]
                ev["refs"].append(f"{e.source} {e.refs}")
                ev["sources"].add(e.source)
                ev["how"].add(how)
                ev["variety"] |= var
                ev["surface"].add(surf)
                ev["texts"].append(f"[{e.source} {e.refs}] {e.text}")
                if count_ok is not None:
                    ev["count_ok"].append(count_ok)
        for e in other:
            entry_rows.append({
                "dravya_id": herb, "source": e.source, "refs": e.refs, "headword": e.head,
                "relation": ("Amarakośa set containing the name – which plant? (check)" if e.source == "AK"
                             else "list mentioning the herb (not its synonym entry)" if tok_key_in(e.head, keys)
                             else f"name used INSIDE the entry of another plant: '{e.head}'"),
                "stated_count": e.count or "",
                "names_found": len(e.names), "count_check": "", "names": ", ".join(n[0] for n in e.names),
                "verse_text": e.text})

        # which plants does MW say the entry's names are?
        bot_votes = Counter()
        for n in evidence:
            for b in sk.mw().get(n, []):
                bot_votes[b] += 1
        consensus = {b for b, c in bot_votes.most_common(3) if c >= 2}

        other_heads = defaultdict(list)
        for e in other:
            if tok_key_in(e.head, keys):     # table of contents / list that merely mentions our herb
                continue
            for n, *_ in e.names:
                other_heads[n].append(f"{e.head} ({e.source} {e.refs})")

        for n, ev in evidence.items():
            bots = sk.mw().get(n, [])
            mw_known = n in sk.mw()
            mw_agrees = bool(consensus & set(bots))
            homs = homonym_refs(corpus, n)
            shared = sorted(set(other_heads.get(n, [])))
            nsrc = len(ev["sources"] - {"AK"}) + (1 if "AK" in ev["sources"] else 0)
            count_ok = any(ev["count_ok"])
            flags = []
            if ev["variety"]:
                flags.append("listed after 'anyā/anyat/pūrvā/uttarā' (another variety?)")
            if ev["variety"] and any(x.endswith(("āhvā", "saṃjñikā", "saṃjñakā", "āhvayā")) for x in ev["surface"]):
                flags.append("written as 'called …' (regional / descriptive name?)")
            if "split" in ev["how"]:
                flags.append("split from a run-together word – check the split")
            if "unknown" in ev["how"]:
                flags.append("not in Monier-Williams – spelling/sandhi uncertain")
            if shared:
                flags.append("also listed in entries of other plants")
            if homs:
                flags.append("RN lists it as a word with several meanings")
            if ev["sources"] == {"AK"}:
                flags.append("Amarakośa only (set boundary uncertain)")

            if ev["how"] == {"ak_next"} or ev["how"] <= {"ak_next", "unknown"} and ev["sources"] == {"AK"}:
                flags.append("from the next Amarakośa half-verse (may be a different set)")
            if "unknown" in ev["how"] or (ev["sources"] == {"AK"} and (not mw_agrees or "ak_next" in ev["how"])):
                conf = "low"
            elif ev["sources"] == {"AK"}:
                conf = "medium"
            elif nsrc >= 2 or (mw_known and (mw_agrees or count_ok)):
                conf = "high"
            else:
                conf = "medium"
            status = "uncertain" if (shared or homs or ev["variety"] or conf == "low") else "draft"
            cand_rows.append({
                "dravya_id": herb, "name_iast": n, "name_dev": sk.to_dev(n), "confidence": conf,
                "suggested_status": status, "n_sources": nsrc, "found_in": "; ".join(ev["refs"]),
                "count_check_ok": "yes" if count_ok else ("no" if ev["count_ok"] else "n/a"),
                "in_monier_williams": "yes" if mw_known else "no", "mw_botanical": ", ".join(bots),
                "mw_agrees_with_entry": "yes" if mw_agrees else "no",
                "shared_with_entries_of": "; ".join(shared), "homonym_verses": " || ".join(homs[:3]),
                "flags": "; ".join(flags), "surface_forms": ", ".join(sorted(ev["surface"])),
                "evidence_verses": " || ".join(dict.fromkeys(ev["texts"])),
                "expert_decision": "", "expert_comment": ""})
        n_own = sum(1 for e in own if e.source != "AK")
        heads = sorted({e.head for e in other if not tok_key_in(e.head, keys) and e.source != "AK"})
        summary_rows.append({
            "dravya_id": herb, "names_found": len(evidence),
            "own_entries": "; ".join(f"{e.source} {e.refs}" for e in own) or "NONE FOUND",
            "note": ("" if n_own else "No synonym entry of its own in RN/AN/BPN(partial). ") +
                    (f"Its name also appears inside entries of: {', '.join(heads[:12])}" if heads else "")})
    return {"candidates": cand_rows, "entries": entry_rows, "summary": summary_rows}


README = [
    "PARYĀYA FINDER – candidate synonyms, generated automatically. NOTHING here is verified yet.",
    "",
    "summary     – per herb: own entries found, and other plants that share its name.",
    "candidates  – one row per (herb, name) with all evidence. Sorted: high confidence first.",
    "   confidence high   = in the herb's own entry in ≥2 texts, or in one entry and Monier-Williams agrees /",
    "                       the text's own name-count matches",
    "   confidence medium = in one entry only",
    "   confidence low    = word not recognised (sandhi/spelling) or Amarakośa only",
    "   suggested_status 'uncertain' = shared with other plants, homonym, variety, or low confidence",
    "entries     – every entry found. relation 'OWN ENTRY' = the herb's synonym entry;",
    "              otherwise the herb's NAME is used for another plant (headword shown) – identity question.",
    "              count_check compares the number of names the text says it gives with what was extracted.",
    "paste_into_synonyms_tab – rows ready to paste into the 'synonyms' tab of the data sheet (one per name per text).",
    "",
    "Expert review: check 'medium', 'low' and any 'uncertain' row; spot-check ~10 'high' rows.",
    "Write accept / reject / edit in expert_decision.",
    "",
    "Sources (GRETIL, CC BY-NC-SA 4.0): Rājanighaṇṭu (ed. 1933), Aṣṭāṅganighaṇṭu (ed. P.V. Sharma 1973),",
    "Amarakośa, Bhāvaprakāśa (partial, ed. 1947). Monier-Williams via Cologne Digital Sanskrit Dictionaries (CC BY-SA 4.0).",
]


def paste_rows(cands: pd.DataFrame) -> pd.DataFrame:
    rows, n = [], 0
    for r in cands.itertuples():
        for ref in dict.fromkeys(r.found_in.split("; ")):
            src, _, verse = ref.partition(" ")
            n += 1
            rows.append({"syn_id": f"SYA-{n:03d}", "dravya_id": r.dravya_id, "synonym_iast": r.name_iast,
                         "synonym_dev": r.name_dev, "source_id": src, "verse_ref": verse, "meaning": "",
                         "shared_with": r.shared_with_entries_of, "entered_by": "A", "status": r.suggested_status,
                         "checked_by": "", "check_note": f"auto ({r.confidence}); {r.flags}".strip("; "),
                         "vari_decision": "", "vari_note": ""})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--herb", help="only this dravya_id")
    ap.add_argument("--all", action="store_true", help="also Brāhmī and Vacā")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    ensure()
    herbs = dict(SEEDS)
    if args.all:
        herbs.update(OPTIONAL_SEEDS)
    if args.herb:
        herbs = {args.herb: {**SEEDS, **OPTIONAL_SEEDS}[args.herb]}
    corpus = load_all()
    print("verses:", {k: len(v) for k, v in corpus.items()})
    res = run(herbs, corpus)

    order = {"high": 0, "medium": 1, "low": 2}
    cands = pd.DataFrame(res["candidates"])
    cands = cands.sort_values(["dravya_id", "confidence", "n_sources"],
                              key=lambda s: s.map(order) if s.name == "confidence" else s,
                              ascending=[True, True, False])
    entries = pd.DataFrame(res["entries"])
    with pd.ExcelWriter(args.out, engine="openpyxl") as xw:
        pd.DataFrame({"README": README}).to_excel(xw, sheet_name="README", index=False)
        pd.DataFrame(res["summary"]).to_excel(xw, sheet_name="summary", index=False)
        cands.to_excel(xw, sheet_name="candidates", index=False)
        entries.to_excel(xw, sheet_name="entries", index=False)
        paste_rows(cands).to_excel(xw, sheet_name="paste_into_synonyms_tab", index=False)
    print(f"\nwrote {args.out}")
    for herb in herbs:
        c = cands[cands.dravya_id == herb]
        e = entries[entries.dravya_id == herb] if not entries.empty else entries
        own = e[e.relation == "OWN ENTRY"] if not e.empty else e
        print(f"  {herb:14} names: {len(c):3}  (high {sum(c.confidence == 'high')}, medium "
              f"{sum(c.confidence == 'medium')}, low {sum(c.confidence == 'low')})  own entries: {len(own)}  "
              f"other-plant entries: {len(e) - len(own)}")


if __name__ == "__main__":
    main()
