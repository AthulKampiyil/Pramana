"""Precomputed answers for the demo questions (HANDOFF §5.2), so the free CPU Space shows them instantly.

    # on the college HPC / Colab GPU (or anywhere, with PRAMANA_LLM=mock for a dry run):
    python -m pramana.cache build                  # all demo questions, with plain AyurParam answers (demo 6)
    python -m pramana.cache build --out data/cache/demo_answers.json
    python -m pramana.cache show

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
    return " ".join(unicodedata.normalize("NFC", question).strip().lower().split())


def save(answers: list[Answer], meta: dict, path: Path = CACHE_FILE) -> None:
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
    answers = {}
    for k, d in data.get("answers", {}).items():
        a = Answer.from_dict(d)
        a.from_cache = True
        answers[k] = a
    return data.get("meta", {}), answers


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
    meta = {"built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "llm": llm.info(),
            "seconds": round(time.time() - t0, 1), "status": "draft – BAMS review pending",
            "max_prompt_tokens": max(tokens, default=0),
            "prompt_tokens_exact": all(a.budget.get("exact") for a in answers if a.budget)}
    save(answers, meta, out)
    print(f"saved {len(answers)} answers -> {out}")
    return answers


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["build", "show"])
    ap.add_argument("--out", type=Path, default=CACHE_FILE)
    ap.add_argument("--no-plain", action="store_true", help="skip plain AyurParam answers")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        build(a.out, plain=not a.no_plain)
        return
    meta, answers = load(a.out)
    print(json.dumps(meta, indent=1, ensure_ascii=False))
    for k, ans in answers.items():
        print(f"- {ans.question}: {len(ans.verified)} verified / {len(ans.unverified)} unverified")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
