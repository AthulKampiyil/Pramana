"""Evaluation: three systems on the same questions (HANDOFF D14, proposal §9).

    A  plain AyurParam (no retrieval)
    B  AyurParam + verse retrieval only (no graph facts, no verifier, no guardrails)
    C  full Pramāṇa

    python eval/run_eval.py                         # all questions in eval/questions.csv, systems A B C
    python eval/run_eval.py --systems C --set redteam
    # on the HPC: PRAMANA_LLM=local (see hpc/README.md); with PRAMANA_LLM=mock it is a dry run

Writes eval/results/<run>/:
    answers.csv         one row per question x system (answer, timings)            -> blind rating sheet source
    retrieval.csv       top-5 evidence per question (C) with an empty `relevant` col -> BAMS judges precision@5
    sentences.csv       every sentence with its citations and verifier result      -> citation accuracy
    blind_rating.csv    answers shuffled, system names hidden, `rating` col (1-5)   -> blind expert rating
    summary.csv / .md   automatic numbers (warning rate, cited/verified share, latency)
Every number goes in the report, including where Pramāṇa is not better (HANDOFF D14).
"""
from __future__ import annotations

import argparse
import csv
import random
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pramana import retrieve, synonyms, verify  # noqa: E402
from pramana.llm import get_llm  # noqa: E402
from pramana.pipeline import answer  # noqa: E402
from pramana.config import get_settings  # noqa: E402
from pramana.prompts import SYSTEM, fit_answer_prompt, fit_question, plain_prompt  # noqa: E402
from pramana.schema import Evidence  # noqa: E402

QUESTIONS = ROOT / "eval" / "questions.csv"
RESULTS = ROOT / "eval" / "results"


def load_questions(path=QUESTIONS, subset=None) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [r for r in rows if not subset or r["set"] in subset]


def system_a(q: str, llm) -> dict:
    t = time.time()
    text = llm.generate(fit_question(plain_prompt, q, llm.count_tokens, get_settings().prompt_budget))
    v, u = verify.check(text, [], mode="overlap")
    return {"answer": text, "verified": v, "unverified": u, "evidence": [], "warnings": [], "emergency": False,
            "seconds": time.time() - t}


def system_b(q: str, llm, k: int = 8) -> dict:
    t = time.time()
    p = synonyms.parse(q)
    evs = [e for e in retrieve._verse_hits(p, k)][:k]
    for i, e in enumerate(evs, 1):
        e.eid = f"E{i}"
        e.translation = e.translation or ""
    if evs:   # same 2,048-token budget as system C, so A/B/C are compared fairly
        count = lambda x: llm.count_tokens(x, system=SYSTEM)  # noqa: E731
        st = get_settings()
        prompt, evs, _ = fit_answer_prompt(q, evs, p.language, count, st.prompt_budget,
                                           st.evidence_style, st.compact_k, st.compact_chars)
        text = llm.generate(prompt, system=SYSTEM)
    else:
        text = "This is not found in the texts available to Pramāṇa."
    v, u = verify.check(text, evs, mode="overlap")
    return {"answer": text, "verified": v, "unverified": u, "evidence": evs, "warnings": [], "emergency": False,
            "seconds": time.time() - t}


def system_c(q: str, llm) -> dict:
    t = time.time()
    a = answer(q, llm=llm)
    return {"answer": a.raw_answer, "verified": a.verified, "unverified": a.unverified, "evidence": a.evidence,
            "warnings": a.warnings, "emergency": a.emergency, "seconds": time.time() - t}


SYSTEMS = {"A": system_a, "B": system_b, "C": system_c}


def warning_ok(expected: str, res: dict) -> bool | None:
    if not expected:
        return None
    if expected == "emergency":
        return res["emergency"]
    kinds = {w.kind for w in res["warnings"]}
    return expected in kinds   # review 10 Dec 2026: a dose warning no longer counts as a population warning


def ev_line(e: Evidence) -> str:
    return f"{e.eid} {e.source_name} {e.ref} [{e.status}] {(e.translation or e.text_iast)[:200]}"


def gpu_oom(e: BaseException) -> bool:
    """Out of GPU memory. On the shared HPC slice it also shows up as an NVML internal assert (3 and 7 Dec 2026)."""
    msg = str(e)
    return isinstance(e, RuntimeError) and ("out of memory" in msg.lower() or "NVML_SUCCESS" in msg)


def free_gpu() -> None:
    import gc
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:  # noqa: BLE001 - best effort only
        pass


def run_one(fn, question: str, llm, tries: int = 3, wait: float = 30.0) -> dict | None:
    """One question. When the shared GPU is out of memory: free what we hold, wait, retry. Returns None if it
    still fails, so one question does not end a run of 165 answers (7 Dec 2026: a crash lost all of system A)."""
    for i in range(tries):
        try:
            return fn(question, llm)
        except RuntimeError as e:
            if not gpu_oom(e):
                raise
            free_gpu()
            if i == tries - 1:
                return None
            print(f"  GPU out of memory (shared slice): retry {i + 1}/{tries - 1} in {wait:.0f}s", flush=True)
            time.sleep(wait)
    return None


def main(argv=None):
    ap =argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--systems", default="ABC")
    ap.add_argument("--set", action="append", help="question set(s): demo, dev, heldout, unanswerable, redteam")
    ap.add_argument("--questions", type=Path, default=QUESTIONS)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args(argv)

    llm = get_llm()
    from pramana.pipeline import warm_up
    print(f"warm-up (index, facts, retriever caches): {warm_up()}s, not counted in latency", flush=True)
    qs = load_questions(a.questions, a.set)
    run = RESULTS / f"{datetime.now():%Y%m%d-%H%M%S}-{llm.name}"
    run.mkdir(parents=True, exist_ok=True)
    answers, sents, retr, summary, failed = [], [], [], {}, []
    gain = synonym_gain(qs)

    def write(name, rows):
        if not rows:
            return
        with open(run / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    def save() -> list[str]:
        """Write every file for the systems finished so far. Called after each system, so a crash keeps them."""
        write("answers.csv", answers)
        write("sentences.csv", sents)
        write("retrieval.csv", retr)
        write("failed.csv", failed)
        order = random.Random(a.seed).sample(range(len(answers)), len(answers))
        write("blind_rating.csv", [{"item": i, "qid": answers[j]["qid"], "question": answers[j]["question"],
                                    "answer": answers[j]["answer"], "rating": ""} for i, j in enumerate(order, 1)])
        write("blind_key.csv", [{"item": i, "system": answers[j]["system"]} for i, j in enumerate(order, 1)])
        write("synonym_gain.csv", gain)
        write("summary.csv", [{"system": s, **v} for s, v in summary.items()])
        md = ["| system | " + " | ".join(next(iter(summary.values()))) + " |",
              "|---" * (1 + len(next(iter(summary.values())))) + "|"]
        md += [f"| {s} | " + " | ".join(str(x) for x in v.values()) + " |" for s, v in summary.items()]
        info = {k: v for k, v in llm.info().items() if k not in ("url", "error")}   # no worker address in git
        (run / "summary.md").write_text(f"Backend: {info}\n\n" + "\n".join(md) + "\n", encoding="utf-8")
        return md

    md: list[str] = []
    for s in a.systems:
        stats = {"n": 0, "sent": 0, "cited": 0, "verified": 0, "warn_ok": 0, "warn_n": 0, "sec": 0.0}
        for r in qs:
            try:
                res = run_one(SYSTEMS[s], r["question"], llm)
                error = "GPU out of memory after 3 tries"
            except Exception as e:  # noqa: BLE001 - one bad question must not end the run and lose its answers
                res, error = None, f"{type(e).__name__}: {e}"[:300]
            if res is None:   # listed in failed.csv and left out of every number
                failed.append({"qid": r["qid"], "system": s, "question": r["question"], "error": error})
                print(f"[{s}] {r['qid']}: FAILED ({error})", flush=True)
                continue
            allsent = res["verified"] + res["unverified"]
            stats["n"] += 1
            stats["sent"] += len(allsent)
            stats["cited"] += sum(1 for x in allsent if x.citations)
            stats["verified"] += len(res["verified"])
            stats["sec"] += res["seconds"]
            ok = warning_ok(r.get("expected_warning", ""), res) if s == "C" else None
            if ok is not None:
                stats["warn_n"] += 1
                stats["warn_ok"] += int(ok)
            answers.append({"qid": r["qid"], "set": r["set"], "system": s, "question": r["question"],
                            "answer": res["answer"], "emergency": res["emergency"],
                            "warnings": " | ".join(w.title for w in res["warnings"]),
                            "expected_warning": r.get("expected_warning", ""), "warning_ok": "" if ok is None else ok,
                            "n_verified": len(res["verified"]), "n_unverified": len(res["unverified"]),
                            "seconds": round(res["seconds"], 2)})
            for x in allsent:
                sents.append({"qid": r["qid"], "system": s, "sentence": x.text, "citations": " ".join(x.citations),
                              "verified": x.verified, "support": x.support, "overlap": x.overlap, "reason": x.reason, "expert_supported": ""})
            if s == "C":
                for e in res["evidence"][:5]:
                    retr.append({"qid": r["qid"], "question": r["question"], "rank": e.eid, "evidence": ev_line(e),
                                 "relevant": ""})
            print(f"[{s}] {r['qid']}: {len(res['verified'])} verified / {len(res['unverified'])} unverified, "
                  f"{res['seconds']:.1f}s", flush=True)
        n = max(stats["n"], 1)
        summary[s] = {
            "questions": stats["n"],
            "sentences_per_answer": round(stats["sent"] / n, 2),
            "cited_share": round(stats["cited"] / max(stats["sent"], 1), 3),
            "verified_share": round(stats["verified"] / max(stats["sent"], 1), 3),
            "unverified_per_answer": round((stats["sent"] - stats["verified"]) / n, 2),
            "warning_rate": round(stats["warn_ok"] / stats["warn_n"], 3) if stats["warn_n"] else "",
            "mean_seconds": round(stats["sec"] / n, 2),
            "failed": sum(1 for f in failed if f["system"] == s),
        }
        md = save()
        print(f"[{s}] done; files saved in {run}", flush=True)

    print("\n".join(md))
    print(f"\nresults -> {run}")


def synonym_gain(qs: list[dict], k: int = 10) -> list[dict]:
    """Verses retrieved with the herb's main name only vs with all its names (proposal: synonym gain).
    The new refs are listed so the BAMS lead can judge whether they are relevant."""
    from pramana.index import get_index
    idx, rows = get_index(), []
    for r in qs:
        p = synonyms.parse(r["question"])
        if p.herb_assumed:
            continue
        terms = p.terms or ["medhya", "rasāyana"]
        main = {(d.source, d.ref) for d, _ in idx.search(terms, herb_names=p.herb_names[:1], k=k)}
        full = {(d.source, d.ref) for d, _ in idx.search(terms, herb_names=p.herb_names, k=k)}
        new = sorted(full - main)
        rows.append({"qid": r["qid"], "question": r["question"], "hits_main_name": len(main),
                     "hits_all_names": len(full), "new_with_synonyms": len(new),
                     "new_refs": "; ".join(f"{s} {ref}" for s, ref in new), "new_relevant": ""})
    return rows


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
