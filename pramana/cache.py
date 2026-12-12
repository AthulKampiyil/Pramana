"""Precomputed answers for the demo questions (HANDOFF §5.2), so the free CPU Space shows them instantly.

    # on the college HPC / Colab GPU (or anywhere, with PRAMANA_LLM=mock for a dry run):
    python -m pramana.cache build                  # all demo questions, with plain AyurParam answers (demo 6)
    python -m pramana.cache build --out data/cache/demo_answers.json
    python -m pramana.cache show
    python -m pramana.cache review                 # Excel sheet for the BAMS reviewer (verdict columns)

The file holds our own output plus the cited verse snippets; commit it after the BAMS lead has reviewed it.
"""
from __future__ import annotations

import argparse
import json
import unicodedata
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .config import CACHE_DIR, DATA
from .schema import Answer

QUESTIONS = DATA / "demo_questions.json"
CACHE_FILE = CACHE_DIR / "demo_answers.json"


def demo_questions() -> list[dict]:
    return json.loads(QUESTIONS.read_text(encoding="utf-8"))


def key(question: str) -> str:
    """Lookup key: same Unicode form, case and spacing, and no closing "?" / "." / "।", so a demo question typed
    without its question mark still finds its checked answer."""
    k = " ".join(unicodedata.normalize("NFC", question).strip().lower().split())
    return k.rstrip(" ?？.!।॥").strip() or k


def save(answers: list[Answer], meta: dict, path: Path = CACHE_FILE) -> None:
    # The cache is committed to a public repository: e-Nighantu text (CCRAS, all rights reserved) must never be in it.
    bad = [f"{a.question[:40]} {e.eid}" for a in answers for e in a.evidence if "enighantu" in (e.note or "").lower()]
    if bad:
        raise ValueError("e-Nighantu verse text in the demo answers (not allowed in git): " + "; ".join(bad)
                         + ". Move data/sources/enighantu away and rebuild the index, then build the cache again.")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"meta": meta, "answers": {key(a.question): a.to_dict() for a in answers}}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def load(path: Path = CACHE_FILE) -> tuple[dict, dict[str, Answer]]:
    if not path.exists():
        return {}, {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:   # a broken cache file must not stop the site: live / evidence answers only
        print(f"[pramana] answer cache not loaded ({e})", flush=True)
        return {}, {}
    if not isinstance(data, dict) or not isinstance(data.get("answers", {}), dict):
        print("[pramana] answer cache not loaded (not a cache file)", flush=True)
        return {}, {}
    answers = {}
    for k, d in data.get("answers", {}).items():
        try:   # one broken entry is skipped, not the whole site
            a = Answer.from_dict(d)
        except (TypeError, ValueError, AttributeError) as e:
            print(f"[pramana] cached answer {k[:60]!r} skipped ({e})", flush=True)
            continue
        a.from_cache = True
        answers[key(k)] = a   # re-keyed: a file written by an older key() still matches
    meta = data.get("meta")
    return (meta if isinstance(meta, dict) else {}), answers


def lookup(question: str, path: Path = CACHE_FILE) -> Answer | None:
    return load(path)[1].get(key(question))


def build(out: Path = CACHE_FILE, plain: bool = True) -> list[Answer]:
    from .llm import get_llm
    from .pipeline import answer, warm_up
    llm = get_llm()
    print(f"warm-up (index, facts, retriever caches): {warm_up()}s", flush=True)
    answers = []
    t0 = time.time()
    for item in demo_questions():
        print(f"[{item['id']}] {item['question']}", flush=True)
        a = answer(item["question"], llm=llm, include_plain=plain and item.get("plain", False))
        b = a.budget
        print(f"   {len(a.verified)} verified, {len(a.unverified)} unverified, {len(a.evidence)} evidence, "
              f"{a.timings.get('total', 0):.1f}s", flush=True)
        if b:
            print(f"   prompt {b['prompt_tokens']}/{b['limit']} tokens ({'exact' if b.get('exact') else 'estimated'})"
                  + (f", dropped {', '.join(b['dropped'])}" if b["dropped"] else "")
                  + (", shortened" if b["shortened"] else "")
                  + (" — OVER LIMIT" if b.get("over_limit") else ""), flush=True)
        answers.append(a)
    tokens = [a.budget["prompt_tokens"] for a in answers if a.budget]
    meta = {"built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "llm": {k: v for k, v in llm.info().items() if k not in ("url", "error")},   # no worker address in git
            "seconds": round(time.time() - t0, 1), "status": "draft – BAMS review pending",
            "max_prompt_tokens": max(tokens, default=0),
            "prompt_tokens_exact": all(a.budget.get("exact") for a in answers if a.budget)}
    save(answers, meta, out)
    print(f"saved {len(answers)} answers -> {out}")
    return answers


REVIEW_COLS = ["question_id", "question", "n", "shown_as", "sentence", "english_checked", "citations",
               "cited_source", "cited_text", "verifier_note",
               "BAMS_correct (yes/no/partly)", "BAMS_source_supports_it (yes/no)", "BAMS_comment"]
QUESTION_COLS = ["question_id", "question", "warnings_shown", "plain_ayurparam_answer",
                 "BAMS_warnings_ok (yes/no)", "BAMS_keep_answer (keep/drop)", "BAMS_comment"]


def review_sheet(path: Path = CACHE_FILE, out: Path | None = None) -> Path:
    """An Excel file for the BAMS reviewer: one row per answer sentence with the verse it cites, empty columns for
    the verdict. The reviewer only judges; nobody edits the model's words (a wrong answer is dropped, not fixed)."""
    import pandas as pd
    out = out or path.with_name(path.stem + "_review.xlsx")
    meta, answers = load(path)
    ids = {key(q["question"]): q["id"] for q in demo_questions()}
    rows, qrows = [], []
    for k, a in answers.items():
        qid = ids.get(k, "")
        ev = {e.eid: e for e in a.evidence}
        for shown, sents in (("verified", a.verified), ("UNVERIFIED (hidden by default)", a.unverified)):
            for s in sents:
                cited = [ev[c] for c in s.citations if c in ev]
                rows.append({
                    "question_id": qid, "question": a.question, "n": len(rows) + 1, "shown_as": shown,
                    "sentence": s.text, "english_checked": s.text_en if s.text_en and s.text_en != s.text else "",
                    "citations": ", ".join(s.citations),
                    "cited_source": "; ".join(f"{e.source_name} {e.ref}".strip() for e in cited),
                    "cited_text": "\n---\n".join((e.text_iast or e.text_dev or "")[:600] + (
                        f"\nEnglish: {e.english()[:400]}" if e.english() else "") for e in cited),
                    "verifier_note": s.reason,
                })
        qrows.append({"question_id": qid, "question": a.question,
                      "warnings_shown": "\n".join(f"{w.title}: {w.text}" for w in a.warnings),
                      "plain_ayurparam_answer": a.plain_answer})
    out.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(out) as xw:
        pd.DataFrame(rows, columns=REVIEW_COLS).astype(object).fillna("").to_excel(xw, sheet_name="sentences", index=False)
        pd.DataFrame(qrows, columns=QUESTION_COLS).astype(object).fillna("").to_excel(xw, sheet_name="questions", index=False)
        pd.DataFrame([{"field": k, "value": str(v)} for k, v in meta.items()]).to_excel(xw, sheet_name="about", index=False)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "show", "review"])
    ap.add_argument("--out", type=Path, default=CACHE_FILE)
    ap.add_argument("--no-plain", action="store_true", help="skip plain AyurParam answers")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        build(a.out, plain=not a.no_plain)
        return
    if a.cmd == "review":
        print("review sheet ->", review_sheet(a.out))
        return
    meta, answers = load(a.out)
    print(json.dumps(meta, indent=1, ensure_ascii=False))
    for k, ans in answers.items():
        print(f"- {ans.question}: {len(ans.verified)} verified / {len(ans.unverified)} unverified")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
