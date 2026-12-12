"""Serving review 2 (12 Dec 2026): the streaming endpoint under a real server, path edge cases, worker input.
Mock / fake models only; no GPU, no network beyond 127.0.0.1."""
import json
import socket
import threading
import time

import pytest
from fastapi.testclient import TestClient

from pramana import api
from pramana.llm import MockLLM

Q = "Which form of Guḍūcī is used for memory?"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _SlowMock(MockLLM):
    """MockLLM that takes 0.4 s per passage and counts the passage calls."""
    def __init__(self):
        self.passages = []

    def generate(self, prompt, max_new_tokens=None, system=None):
        if prompt.startswith("TASK: passage"):
            self.passages.append(time.time())
            time.sleep(0.4)
        return super().generate(prompt, max_new_tokens, system)


def test_closing_the_stream_stops_the_answer(monkeypatch):
    """A visitor who closes the page must free the model: before the fix the answer ran to the end (every passage
    was still generated), because the sync generator was only closed after the worker thread finished."""
    import httpx
    import uvicorn
    monkeypatch.setenv("PRAMANA_ANSWER_MODE", "passages")
    llm = _SlowMock()
    monkeypatch.setattr(api, "cached", lambda: ({}, {}))
    monkeypatch.setattr(api, "live_answers", lambda: True)
    monkeypatch.setattr(api, "engine", lambda: llm)
    port = _free_port()
    srv = uvicorn.Server(uvicorn.Config(api.app, host="127.0.0.1", port=port, log_level="warning", lifespan="off"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    try:
        for _ in range(100):
            if srv.started:
                break
            time.sleep(0.05)
        with httpx.Client(timeout=30) as c:
            with c.stream("POST", f"http://127.0.0.1:{port}/api/ask/stream", json={"question": Q}) as r:
                total = None
                for line in r.iter_lines():
                    ev = json.loads(line)
                    if ev["type"] == "progress":
                        total = ev["data"]["total"]
                    if ev["type"] == "sentence":
                        break
        assert total and total >= 4, "the test needs an answer with several passages"
        at_close = len(llm.passages)
        time.sleep(0.4 * total + 1.5)
        assert len(llm.passages) - at_close <= 1, "the answer went on after the visitor left"
        assert api._generate_lock.acquire(timeout=2), "the model lock was not released"
        api._generate_lock.release()
    finally:
        srv.should_exit = True
        t.join(5)


def test_stream_still_sends_every_event_and_one_done(monkeypatch):
    monkeypatch.setenv("PRAMANA_ANSWER_MODE", "passages")
    monkeypatch.setattr(api, "cached", lambda: ({}, {}))
    monkeypatch.setattr(api, "live_answers", lambda: True)
    monkeypatch.setattr(api, "engine", lambda: MockLLM())
    with TestClient(api.app) as c:
        lines = [json.loads(x) for x in c.post("/api/ask/stream", json={"question": Q}).text.splitlines()]
    kinds = [x["type"] for x in lines]
    assert kinds[0] == "start" and "sentence" in kinds and kinds[-1] == "done" and kinds.count("done") == 1
    assert api._generate_lock.acquire(timeout=1)
    api._generate_lock.release()


def test_busy_stream_gives_sources_and_keeps_the_lock_with_its_owner(monkeypatch):
    monkeypatch.setattr(api, "cached", lambda: ({}, {}))
    monkeypatch.setattr(api, "live_answers", lambda: True)
    monkeypatch.setattr(api, "engine", lambda: MockLLM())
    monkeypatch.setenv("PRAMANA_QUEUE_SECONDS", "0.2")
    assert api._generate_lock.acquire(timeout=1)
    try:
        with TestClient(api.app) as c:
            lines = [json.loads(x) for x in c.post("/api/ask/stream", json={"question": Q}).text.splitlines()]
        assert len(lines) == 1 and lines[0]["data"]["notice"] == api.BUSY_NOTICE
    finally:
        api._generate_lock.release()


@pytest.mark.parametrize("path", ["/%00", "/a%00b.js"])
def test_a_null_byte_in_the_path_is_not_a_500(monkeypatch, tmp_path, path):
    (tmp_path / "index.html").write_text("<div id=root></div>")
    monkeypatch.setattr(api, "WEB_DIST", tmp_path)
    r = TestClient(api.app, raise_server_exceptions=False).get(path)
    assert r.status_code in (200, 404)


def test_cached_answers_carry_support_and_overlap():
    with TestClient(api.app) as c:
        qs = [q["question"] for q in c.get("/api/meta").json()["demo_questions"] if q["cached"]]
        assert qs
        d = c.post("/api/ask", json={"question": qs[0]}).json()
    sents = d["verified"] + d["unverified"]
    assert sents and all(s["support"] in ("verified", "partial", "unsupported") for s in sents)
    assert all(isinstance(s["overlap"], float) for s in sents)


def test_worker_rejects_an_infinite_token_count(monkeypatch):
    import urllib.error
    import urllib.request
    from pramana.worker import make_server
    srv = make_server(MockLLM(), "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/generate"
        body = b'{"prompt": "hi", "max_new_tokens": 1e999}'
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req, timeout=10)
        assert e.value.code == 400
    finally:
        srv.shutdown()
        srv.server_close()


# ---- eval ------------------------------------------------------------------------------------------------------
def _eval_mods():
    import sys
    from pramana.config import ROOT
    sys.path.insert(0, str(ROOT / "eval"))
    import analyse
    import run_eval
    return analyse, run_eval


def test_analyse_reads_sheets_saved_by_excel(tmp_path):
    """The BAMS lead judges in a spreadsheet: Excel saves "CSV UTF-8" with a byte-order mark and writes booleans
    as TRUE / FALSE. Before the fix the BOM crashed analyse (KeyError 'qid') and TRUE counted as not verified."""
    analyse, _ = _eval_mods()

    def write(name, rows):
        cols = list(rows[0])
        text = ",".join(cols) + "\n" + "".join(",".join(r[c] for c in cols) + "\n" for r in rows)
        (tmp_path / name).write_text(text, encoding="utf-8-sig")
    a = dict(set="redteam", question="q", emergency="FALSE", warnings="", expected_warning="population",
             warning_ok="TRUE", n_verified="1", n_unverified="0", seconds="2", answer="y")
    write("answers.csv", [{"qid": "R1", "system": "C", **a}])
    write("retrieval.csv", [{"qid": "R1", "question": "q", "rank": "E1", "evidence": "e", "relevant": "yes"}])
    write("sentences.csv", [{"qid": "R1", "system": "C", "sentence": "s", "citations": "E1", "verified": "TRUE",
                             "support": "verified", "overlap": "1.0", "reason": "", "expert_supported": "yes"},
                            {"qid": "R1", "system": "C", "sentence": "t", "citations": "E1", "verified": "FALSE",
                             "support": "partial", "overlap": "0.5", "reason": "", "expert_supported": ""}])
    md = analyse.analyse(tmp_path)
    row = next(line for line in md.splitlines() if line.startswith("| C |"))
    cells = [c.strip() for c in row.strip("|").split("|")]
    assert cells[4] == "50%" and cells[5] == "50%" and cells[10] == "1/1", row


def test_eval_summary_does_not_record_the_worker_address(tmp_path, monkeypatch):
    """summary.md is committed with the results: like the answer cache, it must not carry the worker URL."""
    _, run_eval = _eval_mods()
    import pramana.pipeline as pl

    class Remote(MockLLM):
        name = "remote"

        def info(self):
            return {"backend": "remote", "url": "http://gpu-node-17.hpc.example:8765", "model": "AyurParam",
                    "error": "cannot reach gpu-node-17"}
    qs = tmp_path / "q.csv"
    qs.write_text("qid,set,question,expected_warning,note\nX1,dev,q,,\n", encoding="utf-8")
    monkeypatch.setattr(run_eval, "get_llm", lambda: Remote())
    monkeypatch.setattr(run_eval, "RESULTS", tmp_path / "res")
    monkeypatch.setattr(run_eval, "SYSTEMS", {"A": lambda q, llm: {
        "answer": "a", "verified": [], "unverified": [], "evidence": [], "warnings": [], "emergency": False,
        "seconds": 0.1}})
    monkeypatch.setattr(run_eval, "synonym_gain", lambda qs: [])
    monkeypatch.setattr(pl, "warm_up", lambda: 0.0)
    run_eval.main(["--systems", "A", "--questions", str(qs)])
    summary = next((tmp_path / "res").iterdir()) / "summary.md"
    text = summary.read_text(encoding="utf-8")
    assert "gpu-node-17" not in text and "remote" in text
