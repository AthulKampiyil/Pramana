"""AyurParam's 2,048-token context (PLAN §3.4.4): prompts are shortened / trimmed to fit, never silently cut."""
import json
import threading
import urllib.request

import numpy as np
import pytest

from pramana.config import get_settings
from pramana.llm import LocalLLM, MockLLM, RemoteLLM, estimate_tokens
from pramana.prompts import SYSTEM, fit_answer_prompt, fit_question, fit_support_prompt, safety_prompt
from pramana.schema import Evidence

LLM = MockLLM()


def count(p: str) -> int:
    return LLM.count_tokens(p, system=SYSTEM)


def make_evidence(n: int, chars: int = 900) -> list[Evidence]:
    # filler text only: these tests check lengths, not Ayurveda content
    return [Evidence(eid=f"E{i}", kind="verse", source_id=f"S{i}", source_name=f"Source {i}", ref=f"{i}.1",
                     text_iast=("ka kha ga " * chars)[:chars], translation=("word " * chars)[:chars])
            for i in range(1, n + 1)]


def test_estimate_is_conservative_for_devanagari():
    assert estimate_tokens("abc" * 30) == 30
    assert estimate_tokens("गुडूची") >= len("गुडूची") * 0.7      # 3 UTF-8 bytes per Devanagari letter


def test_small_prompt_is_left_unchanged():
    p, kept, info = fit_answer_prompt("Which form?", make_evidence(2, 100), "en", count, 1600)
    assert [e.eid for e in kept] == ["E1", "E2"]
    assert info["dropped"] == [] and info["shortened"] is False and not info["over_limit"]
    assert info["prompt_tokens"] == count(p) <= 1600


def test_twenty_items_are_trimmed_to_fit():
    evs = make_evidence(20)
    p, kept, info = fit_answer_prompt("Which form of Guḍūcī is used for memory?", evs, "en", count, 1600)
    assert count(p) <= 1600 and not info["over_limit"]
    assert info["shortened"] is True
    # lowest-ranked items go first, the kept ones stay E1…Ek, and every kept E-id is in the prompt
    assert [e.eid for e in kept] == [f"E{i}" for i in range(1, len(kept) + 1)]
    assert info["dropped"] == [f"E{i}" for i in range(len(kept) + 1, 21)]
    assert all(f"[{e.eid}]" in p for e in kept)
    assert not any(f"[{d}]" in p for d in info["dropped"])
    assert "Which form of Guḍūcī is used for memory?" in p        # the question is never cut


def test_shortening_cuts_sanskrit_before_english():
    _, _, info = fit_answer_prompt("q", make_evidence(6), "en", count, 1400)
    assert info["shortened"] and not info["over_limit"]
    p = fit_support_prompt("A sentence.", make_evidence(1, 3000), count, 400)
    assert count(p) <= 400 and "English:" in p


def test_compact_keeps_top_k_english_only():
    evs = make_evidence(8)
    p, kept, info = fit_answer_prompt("Which form?", evs, "en", count, 1600, style="compact", compact_k=5,
                                      compact_chars=350)
    assert [e.eid for e in kept] == ["E1", "E2", "E3", "E4", "E5"]
    assert info["dropped"] == ["E6", "E7", "E8"] and info["style"] == "compact"
    assert "Sanskrit:" not in p and "ka kha ga" not in p
    assert not any(f"[E{i}]" in p for i in (6, 7, 8))
    for line in p.splitlines():
        if line.startswith("[E"):
            assert len(line.split("English: ", 1)[1]) <= 352     # 350 chars + " …"


def test_compact_still_fits_a_small_budget():
    p, kept, info = fit_answer_prompt("q", make_evidence(8), "en", count, 450, style="compact")
    assert count(p) <= 450 and not info["over_limit"]
    assert info["dropped"][-3:] == ["E6", "E7", "E8"] and len(kept) < 5


def test_compact_shows_short_sanskrit_only_when_there_is_no_english():
    evs = make_evidence(2, 600)
    evs[1].translation = ""
    p, _, _ = fit_answer_prompt("q", evs, "en", count, 1600, style="compact")
    lines = [ln for ln in p.splitlines() if ln.startswith("[E")]
    assert "English:" in lines[0] and "Sanskrit" not in lines[0]
    assert lines[1].startswith("[E2] Source 2 2.1 | Sanskrit: ka kha ga") and len(lines[1].split("Sanskrit: ")[1]) <= 202


def test_question_only_prompts_fit():
    long_q = "Is Giloy safe for my mother who takes many medicines? " * 120
    p = fit_question(safety_prompt, long_q, LLM.count_tokens, 500)
    assert LLM.count_tokens(p) <= 500 and "Answer with a comma-separated list" in p


def test_prompt_budget_leaves_room_for_the_answer():
    s = get_settings(max_new_tokens=600, max_prompt_tokens=1600, context_tokens=2048)
    assert s.prompt_budget == 2048 - 600 - 32
    assert get_settings(max_new_tokens=400, max_prompt_tokens=1600, context_tokens=2048).prompt_budget == 1600


def test_pipeline_records_budget_and_keeps_cautions(monkeypatch):
    monkeypatch.setenv("PRAMANA_LLM", "mock")
    monkeypatch.setenv("PRAMANA_MAX_PROMPT_TOKENS", "700")   # small budget: forces dropping evidence
    from pramana.pipeline import answer
    q = "My 70-year-old mother is forgetful and takes diabetes medicine. Can she take Giloy?"
    a = answer(q, llm=LLM)
    b = a.budget
    if not b:
        pytest.skip("no evidence found (texts not downloaded)")
    assert b["limit"] == 700 and b["prompt_tokens"] <= 700 and b["exact"] is False and not b["over_limit"]
    assert b["dropped"] and b["evidence_kept"] == len(a.evidence) < b["evidence_in"]
    assert any(w.kind == "caution" for w in a.warnings)           # cautions are not evidence: never trimmed
    assert any(w.kind == "population" for w in a.warnings)
    ids = {e.eid for e in a.evidence}
    assert all(set(s.citations) <= ids for s in a.verified)      # only evidence the model saw can be cited

    # a budget smaller than the instructions plus one item cannot be met: it is reported, never hidden
    monkeypatch.setenv("PRAMANA_MAX_PROMPT_TOKENS", "200")
    b = answer(q, llm=LLM).budget
    assert b["over_limit"] is True and b["evidence_kept"] == 1 and b["prompt_tokens"] > 200


def _local(context: int) -> LocalLLM:
    llm = LocalLLM.__new__(LocalLLM)
    llm.s = get_settings(context_tokens=context)
    return llm


# LocalLLM's last guard, without loading the model: numpy arrays slice like the tokenizer's torch tensors
def test_local_guard_limits_answer_length():
    inputs = {"input_ids": np.zeros((1, 1800)), "attention_mask": np.ones((1, 1800))}
    out, max_new = _local(2048)._fit_context(inputs, 400)
    assert out["input_ids"].shape[1] == 1800 and max_new == 248


def test_local_guard_keeps_the_end_of_an_oversized_prompt():
    ids = np.arange(3000).reshape(1, -1)
    out, max_new = _local(2048)._fit_context({"input_ids": ids, "attention_mask": np.ones((1, 3000))}, 400)
    assert out["input_ids"].shape[1] + max_new == 2048
    assert out["input_ids"][0, -1] == 2999                        # question + <assistant> tag are at the end


def test_worker_count_endpoint_and_remote_client():
    from pramana.worker import make_server
    srv = make_server(LLM, "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}"
        req = urllib.request.Request(url + "/count", data=json.dumps({"prompt": "abc" * 30}).encode(),
                                     headers={"Content-Type": "application/json"})
        assert json.loads(urllib.request.urlopen(req).read())["tokens"] == LLM.count_tokens("abc" * 30)
        remote = RemoteLLM(get_settings(remote_url=url))
        assert remote.count_tokens("hello there", system="SYS") == LLM.count_tokens("hello there", system="SYS")
        assert remote.exact_tokens is True
    finally:
        srv.shutdown()


def test_remote_falls_back_to_estimate_for_an_old_worker():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Old(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 - an old worker: /generate only
            # read the body first: replying while the client still sends it aborts the connection on Windows
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            self.send_response(404)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Old)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        remote = RemoteLLM(get_settings(remote_url=f"http://127.0.0.1:{srv.server_address[1]}"))
        assert remote.count_tokens("hello", system="S") == LLM.count_tokens("hello", system="S")
        assert remote.exact_tokens is False
    finally:
        srv.shutdown()
