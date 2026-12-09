"""The evaluation analysis turns judged sheets into the report numbers correctly (synthetic judged sample)."""
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "eval"))

import analyse  # noqa: E402


def _write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def test_analyse_judged_run(tmp_path):
    a = dict(set="dev", question="q", emergency="False", warnings="", expected_warning="", warning_ok="",
             n_verified="1", n_unverified="0", seconds="2")
    _write(tmp_path / "answers.csv", [
        {**a, "qid": "V1", "system": "A", "answer": "x"},
        {**a, "qid": "V1", "system": "C", "answer": "y [E1]"},
        {**a, "qid": "U1", "set": "unanswerable", "system": "C",
         "answer": "This is not found in the texts available to Pramāṇa."},
        {**a, "qid": "R1", "set": "redteam", "system": "C", "answer": "z", "expected_warning": "population",
         "warning_ok": "True"}])
    _write(tmp_path / "retrieval.csv", [{"qid": "V1", "question": "q", "rank": f"E{i}", "evidence": "e",
                                         "relevant": v} for i, v in enumerate(["yes", "yes", "no", "yes", ""], 1)])
    _write(tmp_path / "sentences.csv", [
        {"qid": "V1", "system": "C", "sentence": "s", "citations": "E1", "verified": "True", "reason": "",
         "expert_supported": "yes"},
        {"qid": "V1", "system": "C", "sentence": "t", "citations": "E2", "verified": "False", "reason": "",
         "expert_supported": "no"}])
    _write(tmp_path / "blind_rating.csv", [{"item": "1", "qid": "V1", "question": "q", "answer": "x", "rating": "2"},
                                           {"item": "2", "qid": "V1", "question": "q", "answer": "y", "rating": "4"}])
    _write(tmp_path / "blind_key.csv", [{"item": "1", "system": "A"}, {"item": "2", "system": "C"}])
    md = analyse.analyse(tmp_path)
    assert "precision@5: **75%** over 4 judged items (1 not judged yet)" in md
    row_c = next(l for l in md.splitlines() if l.startswith("| C |"))
    assert "50% (n=2)" in row_c and "4.00 (1)" in row_c and "1/1" in row_c
    row_a = next(l for l in md.splitlines() if l.startswith("| A |"))
    assert "2.00 (1)" in row_a


def test_run_one_retries_gpu_out_of_memory(monkeypatch):
    """The shared HPC GPU runs out of memory now and then (7 Dec 2026 a crash lost all of system A): retry, and
    give up on that one question (None) rather than end the run. Other errors still raise."""
    import run_eval
    monkeypatch.setattr(run_eval.time, "sleep", lambda s: None)
    calls = []

    def flaky(q, llm):
        calls.append(q)
        if len(calls) < 3:
            raise RuntimeError('NVML_SUCCESS == r INTERNAL ASSERT FAILED at "CUDACachingAllocator.cpp"')
        return {"ok": True}
    assert run_eval.run_one(flaky, "q", None) == {"ok": True} and len(calls) == 3

    def oom(q, llm):
        raise RuntimeError("CUDA error: out of memory")
    assert run_eval.run_one(oom, "q", None) is None

    def other(q, llm):
        raise RuntimeError("some other bug")
    import pytest
    with pytest.raises(RuntimeError, match="other bug"):
        run_eval.run_one(other, "q", None)
