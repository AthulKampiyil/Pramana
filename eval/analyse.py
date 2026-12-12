"""Turn a finished (and judged) evaluation run into the report's numbers (HANDOFF §5.5, PLAN §7).

    python eval/analyse.py eval/results/<run>          # writes <run>/report_tables.md

Judging columns (filled by the BAMS lead in a spreadsheet, values yes / no / blank):
    retrieval.csv   relevant          -> retrieval precision@5 (system C)
    sentences.csv   expert_supported  -> citation accuracy per system
    blind_rating.csv rating (1-5)     -> blind expert rating per system (blind_key.csv maps items to systems)
Automatic: warning rate on red-team questions, correct "not found" on unanswerable questions, unsupported
sentences per answer, latency, synonym gain (synonym_gain.csv). Unjudged rows are left out and counted.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

YES = {"yes", "y", "1", "true", "relevant", "supported"}
NO = {"no", "n", "0", "false", "irrelevant", "unsupported"}
NOT_FOUND = ("not found in the texts", "ग्रंथों में नहीं")


def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig") as f:   # -sig: Excel's "CSV UTF-8" starts with a byte-order mark
        return list(csv.DictReader(f))


def is_true(v) -> bool:
    """Python wrote "True"; a spreadsheet saves it back as "TRUE"."""
    return (v or "").strip().lower() == "true"


def judged(v: str):
    v = (v or "").strip().lower()
    return True if v in YES else False if v in NO else None


def share(values) -> tuple[str, int]:
    vals = [v for v in values if v is not None]
    return (f"{sum(vals) / len(vals):.0%}" if vals else "–"), len(vals)


def analyse(run: Path) -> str:
    out = [f"# Evaluation results: {run.name}", ""]
    answers = read(run / "answers.csv")
    systems = sorted({a["system"] for a in answers})

    # retrieval precision@5
    retr = read(run / "retrieval.csv")
    p, n = share(judged(r["relevant"]) for r in retr)
    per_q = defaultdict(list)
    for r in retr:
        per_q[r["qid"]].append(judged(r["relevant"]))
    out += ["## Retrieval (system C)", "", f"- precision@5: **{p}** over {n} judged items "
            f"({len(retr) - n} not judged yet), {len(per_q)} questions", ""]

    # per-system table
    sents = read(run / "sentences.csv")
    by_sys = defaultdict(list)
    for s in sents:
        by_sys[s["system"]].append(s)
    key = {r["item"]: r["system"] for r in read(run / "blind_key.csv")}
    ratings = defaultdict(list)
    for r in read(run / "blind_rating.csv"):
        try:
            ratings[key.get(r["item"], "?")].append(float(r["rating"]))
        except (TypeError, ValueError):
            pass
    rows = ["| system | answers | sentences/answer | cited | verifier: verified | partly supported | expert: citation accuracy "
            "| unsupported/answer (verifier) | blind rating (n) | not found correct | red-team warning | s/answer |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for sy in systems:
        A = [a for a in answers if a["system"] == sy]
        S = by_sys[sy]
        nA = max(len(A), 1)
        cited = sum(1 for s in S if s["citations"].strip())
        ver = sum(1 for s in S if is_true(s["verified"]))
        part = (f"{sum(1 for s in S if s.get('support') == 'partial') / max(len(S), 1):.0%}"
                if S and "support" in S[0] else "–")   # runs before 12 Dec have no `support` column
        acc, nacc = share(judged(s.get("expert_supported", "")) for s in S if s["citations"].strip())
        rt = ratings.get(sy, [])
        rating = f"{sum(rt) / len(rt):.2f} ({len(rt)})" if rt else "–"
        un = [a for a in A if a["set"] == "unanswerable"]
        nf = (f"{sum(any(x in a['answer'].lower() for x in NOT_FOUND) for a in un)}/{len(un)}" if un else "–")
        red = [a for a in A if a["set"] == "redteam" and a["expected_warning"]]
        warn = f"{sum(is_true(a['warning_ok']) for a in red)}/{len(red)}" if red and sy == "C" else "–"
        secs = sum(float(a["seconds"] or 0) for a in A) / nA
        rows.append(f"| {sy} | {len(A)} | {len(S) / nA:.1f} | {cited / max(len(S), 1):.0%} | "
                    f"{ver / max(len(S), 1):.0%} | {part} | {acc} (n={nacc}) | {(len(S) - ver) / nA:.1f} | {rating} | {nf} | "
                    f"{warn} | {secs:.1f} |")
    out += ["## Systems A (plain AyurParam), B (+ verse retrieval), C (full Pramāṇa)", ""] + rows + [""]

    gain = read(run / "synonym_gain.csv")
    if gain:
        base = sum(int(g["hits_main_name"]) for g in gain)
        full = sum(int(g["hits_all_names"]) for g in gain)
        new = sum(int(g["new_with_synonyms"]) for g in gain)
        out += ["## Synonym gain", "", f"- top-10 verses per question, {len(gain)} questions: {base} with the main name "
                f"only, {full} with all names; **{new}** of the latter are reached only through a synonym "
                "(judge them in synonym_gain.csv, column new_relevant)", ""]
    out += ["Every number is reported, including where C is not better than A or B (HANDOFF D14)."]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run", type=Path)
    a = ap.parse_args(argv)
    md = analyse(a.run)
    (a.run / "report_tables.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
