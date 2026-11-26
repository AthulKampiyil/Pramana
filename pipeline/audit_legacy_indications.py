"""Card P1-C0-06: look for a verse behind every `legacy_unsourced` indication row.

    python pipeline/audit_legacy_indications.py      # writes data/proposed/P1-C0-06_indications_audit.csv

For each row it searches the open texts loaded by pipeline/paryaya/corpus.py (RN, AN, BPN, AK, and the SARIT Saṃhitās CS, SS, AH)
for a verse that contains BOTH a name of the herb AND a word for the condition.
  found     = herb name and condition word in the same verse
  partial   = in neighbouring verses (±1) of the same text, or only via an ambiguous name (e.g. amṛtā)
  not_found = nothing
Matching is deliberately strict (word-initial condition stems; herb names only in their case forms), so it misses mentions
inside long compounds; "not_found" means "not found by this search", not "no verse exists".
It only SUGGESTS; a student decides each row in the Google Sheet. The search terms below are spelling
variants of the condition names already in the sheet, not new data.
"""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline"))

import build_kb  # noqa: E402
from pipeline.paryaya.corpus import load_everything  # noqa: E402
from pipeline.paryaya.find_synonyms import OPTIONAL_SEEDS, SEEDS  # noqa: E402
from pipeline.paryaya.sanskrit import tokens  # noqa: E402

OUT = ROOT / "data" / "proposed" / "P1-C0-06_indications_audit.csv"

# herbs not covered by the Paryāya Finder seeds (non-core herbs from the old table)
EXTRA_NAMES = {"ashvagandha": ["aśvagandhā"], "tagara": ["tagara"], "jatamamsi": ["jaṭāmāṃsī"]}
# names that also mean other plants: a hit through them is only "partial"
AMBIGUOUS = {"amṛtā", "yaṣṭī", "madhuka", "maṇḍūkī", "brāhmī"}

# condition (as written in the sheet) -> IAST stems to look for inside verse words
CONDITION_STEMS = {
    "Anavasthita Citta": ["anavasthit"], "Apasmara": ["apasmār", "apasmṛt"], "Avāk": ["avāk", "mūkatv"],
    "Bhaya": ["bhaya", "bhīti"], "Budhibhramsha": ["buddhibhraṃś", "buddhināś"],
    "Chittabhrama": ["cittabhram", "cittavibhram"], "Dhritikshaya": ["dhṛtikṣay"], "Dhī-vibhrama": ["dhīvibhram"],
    "Dhṛti-hāni": ["dhṛtihān"], "Durmana": ["durman"], "Gadgadam": ["gadgad"], "Klama": ["klam"],
    "Kopanam": ["kopan"], "Krodha": ["krodh"], "Mada": ["madāpah", "madaghn", "madahṛ", "madahar", "madātyay"],
    "Mano-vibhrama": ["manovibhram"], "Mathibhramsha": ["matibhraṃś"], "Moorcha": ["mūrch"],
    "Mūkata": ["mūkat", "mūkatv"], "Ojokshaya": ["ojaḥkṣay", "ojokṣay", "ojas"], "Pralapa": ["pralāp", "pralap"],
    "Rosham": ["roṣ"], "Shoka": ["śok"], "Smriti bhramsha": ["smṛtibhraṃś", "smṛti"],
    "Smritihani": ["smṛtihān", "smṛti"], "Smritinasa": ["smṛtināś", "smṛti"], "Svarabheda": ["svarabhed", "svarabhaṅg"],
    "Tandra": ["tandr"], "Unmada": ["unmād", "unmad"], "Vishada": ["viṣād"], "Vāk-vaiguṇya": ["vāgvaiguṇy", "vāksaṅg", "vāgdoṣ"],
}


def herb_names(data):
    names = {**SEEDS, **OPTIONAL_SEEDS, **EXTRA_NAMES}
    names = {k: list(v) for k, v in names.items()}
    for r in data["synonyms"].itertuples():
        n = str(r.synonym_iast).strip().lower()
        if n and n not in names.setdefault(r.dravya_id, []):
            names[r.dravya_id].append(n)
    return names


def name_prefixes(n):
    """Word beginnings that mean this herb name in any case form.
    ī-stems (brāhmī): brāhmī-, brāhmy-   (not brāhmaṇa)   ā-stems (vacā): vacā-, vacay-   (not vacaḥ "speech")
    other names: the full name."""
    n = n.lower()
    if n.endswith("ī"):
        return (n, n[:-1] + "y")
    if n.endswith("ā"):
        return (n, n[:-1] + "ay")
    return (n,)


def name_hit(toks, names):
    """Return (name, ambiguous?) for the first verse word that starts with a form of a herb name."""
    for n in names:
        pre = name_prefixes(n)
        if any(t.startswith(pre) for t in toks):
            return n, n.lower() in AMBIGUOUS
    return None, False


def cond_hit(toks, stems):
    for s in stems:              # the condition word must START a word (inside compounds gives false hits:
        for t in toks:           # brahmadaṇḍī ⊃ mada, gavākṣī ⊃ vāk); misses mid-compound mentions
            if t.startswith(s):
                return t
    return None


def main():
    data = build_kb.load_sheet(build_kb.DEFAULT_SHEET)
    ind = data["indications"]
    rows = ind[ind["status"] == "legacy_unsourced"]
    names = herb_names(data)
    corpus = load_everything()   # Nighaṇṭus + Amarakośa + Caraka/Suśruta/Aṣṭāṅga Hṛdaya (SARIT)
    toks = {src: [tokens(v.text.replace("-", "")) for v in vs] for src, vs in corpus.items()}

    out = []
    for r in rows.itertuples():
        stems = CONDITION_STEMS.get(r.condition, [r.condition.lower()])
        best = None  # (rank, src, ref, name, word, text)
        for src, vs in corpus.items():
            for i, v in enumerate(vs):
                n, amb = name_hit(toks[src][i], names.get(r.dravya_id, []))
                if not n:
                    continue
                for j in (i, i - 1, i + 1):
                    if 0 <= j < len(vs):
                        w = cond_hit(toks[src][j], stems)
                        if w:
                            rank = 0 if (j == i and not amb) else 1
                            if best is None or rank < best[0]:
                                best = (rank, src, v.ref if j == i else f"{v.ref} (+{vs[j].ref})", n, w,
                                        vs[j].text[:160])
                            break
                if best and best[0] == 0:
                    break
            if best and best[0] == 0:
                break
        if best:
            conf = "found" if best[0] == 0 else "partial"
            action = "review: check the verse, then add source_id/verse_ref" if conf == "found" else "review"
            out.append([r.ind_id, r.dravya_id, r.condition, r.faculty_affected, best[1], best[2], best[3], best[4],
                        best[5], conf, action])
        else:
            core = data["dravyas"].set_index("dravya_id").loc[r.dravya_id, "core"] == "yes"
            action = ("review: search Saṃhitās (Caraka/Suśruta/AH) – not yet searchable" if core
                      else "review: non-core herb (outside Phase 1) – consider parking")
            out.append([r.ind_id, r.dravya_id, r.condition, r.faculty_affected, "", "", "", "", "", "not_found", action])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ind_id", "dravya_id", "condition", "faculty_affected", "candidate_source_id", "candidate_ref",
                    "matched_name", "matched_word", "matched_text", "confidence", "suggested_action"])
        w.writerows(out)
    from collections import Counter
    print(f"wrote {OUT.relative_to(ROOT)}: {len(out)} rows")
    print("by confidence:", dict(Counter(o[9] for o in out)))
    print("found/partial by herb:", dict(Counter(o[1] for o in out if o[9] != "not_found")))


if __name__ == "__main__":
    main()
