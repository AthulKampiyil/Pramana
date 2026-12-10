"""Serving robustness (review, 10 Dec 2026): the API, the answer cache, the model backends, settings and the eval
runner under failure. No model, GPU or network: fake LLMs and monkeypatched pieces only."""
import json
import threading
import time
import urllib.error

import pytest
from fastapi.testclient import TestClient

from pramana import api, cache, config
from pramana.config import get_settings
from pramana.schema import Answer, Sentence

REAL_LOAD_DOTENV = config._load_dotenv   # conftest replaces it with a no-op for every test
Q = "What is the rasa of Guḍūcī satva?"


class FakeLive:
    name = "remote"
    exact_tokens = False

    def count_tokens(self, p, system=None):
        return len(p) // 4

    def generate(self, *a, **k):
        raise OSError("worker down")


@pytest.fixture
def client():
    return TestClient(api.app, raise_server_exceptions=False)


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setattr(api, "cached", lambda: ({}, {}))
    monkeypatch.setattr(api, "live_answers", lambda: True)
    monkeypatch.setattr(api, "engine", lambda: FakeLive())


def _lines(r):
    return [json.loads(x) for x in r.text.splitlines()]


# ---- api.py ---------------------------------------------------------------------------------------------------
def test_everything_failing_still_gives_an_answer_and_a_done_line(client, live, monkeypatch):
    """Live answer fails AND the source search fails: /api/ask was a bare 500 and the stream ended without "done"."""
    import pramana.pipeline as pl

    def broken(*a, **k):
        raise RuntimeError("index broken")
    monkeypatch.setattr(pl, "answer", broken)
    r = client.post("/api/ask", json={"question": Q})
    assert r.status_code == 200 and r.json()["evidence_only"] and r.json()["notice"]
    lines = _lines(client.post("/api/ask/stream", json={"question": Q}))
    assert [x["type"] for x in lines] == ["done"] and lines[0]["data"]["evidence_only"]
    assert api._generate_lock.acquire(timeout=1)   # never left taken
    api._generate_lock.release()


def test_bad_queue_seconds_setting_is_not_a_500(client, live, monkeypatch):
    monkeypatch.setenv("PRAMANA_QUEUE_SECONDS", "twenty")
    r = client.post("/api/ask", json={"question": Q})
    assert r.status_code == 200 and r.json()["evidence_only"]


def test_huge_request_body_is_refused_before_it_is_read(client):
    r = client.post("/api/ask", content=b'{"question": "' + b"x" * 200_000 + b'"}',
                    headers={"content-type": "application/json"})
    assert r.status_code == 413

    def chunks():   # no Content-Length: counted as it arrives
        for _ in range(40):
            yield b"x" * 1024
    r = client.post("/api/ask", content=chunks(), headers={"content-type": "application/json"})
    assert r.status_code == 413
    assert client.post("/api/ask", json={"question": "x" * 501}).status_code == 422   # normal limits unchanged


def test_a_visitor_does_not_hang_while_the_model_loads(client, monkeypatch):
    monkeypatch.setattr(api, "cached", lambda: ({}, {}))
    monkeypatch.setattr(api, "live_answers", lambda: True)
    monkeypatch.setattr(api, "_engine", None)
    monkeypatch.setattr(api, "_engine_error", None)
    monkeypatch.setenv("PRAMANA_ENGINE_WAIT", "0.2")
    assert api._engine_lock.acquire(timeout=1)    # the start-up thread is loading AyurParam
    try:
        t0 = time.time()
        r = client.post("/api/ask", json={"question": Q})
        lines = _lines(client.post("/api/ask/stream", json={"question": Q}))
    finally:
        api._engine_lock.release()
    assert time.time() - t0 < 30
    assert r.status_code == 200 and "starting up" in r.json()["notice"]
    assert lines[-1]["type"] == "done" and "starting up" in lines[-1]["data"]["notice"]


def test_a_failed_model_load_is_logged_marks_ready_and_is_not_retried_by_every_visitor(monkeypatch, capsys):
    import pramana.llm as llm_mod
    import pramana.pipeline as pl
    calls = []

    def boom(*a, **k):
        calls.append(1)
        raise RuntimeError("CUDA out of memory")
    monkeypatch.setattr(pl, "warm_up", lambda: 0.0)
    monkeypatch.setattr(llm_mod, "get_llm", boom)
    monkeypatch.setattr(api, "_engine", None)
    monkeypatch.setattr(api, "_engine_error", None)
    monkeypatch.setattr(api, "_ready", threading.Event())
    import pramana.index as idx
    monkeypatch.setattr(idx, "get_index", lambda: None)
    api._warm()                                   # used to die silently, leaving "ready": false for ever
    assert api._ready.is_set() and "WITHOUT the model" in capsys.readouterr().out
    with pytest.raises(RuntimeError):
        api.engine()
    assert len(calls) == 1                        # the failure is remembered for a while


def test_meta_survives_a_broken_facts_backend(client, monkeypatch):
    def down(open_kb=True):
        raise RuntimeError("PRAMANA_KB=neo4j but Neo4j is unreachable: bolt://secret-host")
    monkeypatch.setattr(api, "kb_status", down)
    for path in ("/api/meta", "/api/health"):
        r = client.get(path)
        assert r.status_code == 200 and "secret-host" not in r.text


def test_meta_shows_only_the_folder_name_of_a_model_path(client, monkeypatch):
    meta = {"llm": {"backend": "local", "model": "/scratch/someuser/models/AyurParam", "device": "cuda"}}
    monkeypatch.setattr(api, "cached", lambda: (meta, {}))
    m = client.get("/api/meta").json()
    assert m["cache"]["llm"]["model"] == "AyurParam" and "someuser" not in json.dumps(m)
    assert api._public_model("bharatgenai/AyurParam") == "bharatgenai/AyurParam"


def test_index_html_is_never_cached_and_files_outside_dist_are_not_served(client, monkeypatch, tmp_path):
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "index.html").write_text("<div id=root></div>")
    (tmp_path / "dist" / "favicon.svg").write_text("<svg/>")
    (tmp_path / "secret.txt").write_text("secret")
    monkeypatch.setattr(api, "WEB_DIST", tmp_path / "dist")
    r = client.get("/")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-cache"
    assert client.get("/some/page").headers["cache-control"] == "no-cache"
    assert client.get("/favicon.svg").text == "<svg/>"
    assert "secret" not in client.get("/..%2Fsecret.txt").text
    assert client.get("/api/nothing").status_code == 404


# ---- cache.py -------------------------------------------------------------------------------------------------
def _cache_file(tmp_path, answers: dict, meta=None):
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"meta": meta or {}, "answers": answers}, ensure_ascii=False), encoding="utf-8")
    return f


def test_one_broken_cached_answer_does_not_take_down_the_others(tmp_path):
    good = Answer(question=Q, verified=[Sentence(text="x")]).to_dict()
    f = _cache_file(tmp_path, {cache.key(Q): good, "bad": {"verified": [{"no_text": 1}]}})
    meta, answers = cache.load(f)
    assert list(answers) == [cache.key(Q)]
    assert cache.load(_cache_file(tmp_path, [])) == ({}, {})
    (tmp_path / "list.json").write_text("[1, 2]")
    assert cache.load(tmp_path / "list.json") == ({}, {})


def test_cache_keys_written_in_another_form_still_match(tmp_path):
    import unicodedata
    nfd = unicodedata.normalize("NFD", "  WHICH form of  Guḍūcī is used for memory? ")
    f = _cache_file(tmp_path, {nfd: Answer(question=nfd).to_dict()})
    assert cache.lookup("Which form of Guḍūcī is used for memory?", f) is not None
    assert cache.lookup("which form of guḍūcī is used for memory", f) is not None   # typed without "?"
    assert cache.key("अमृता के गुण क्या हैं?") == cache.key("अमृता के गुण क्या हैं ।")
    assert cache.key("?") == "?"


# ---- llm.py: LocalLLM decoding loop (tiny fake model; torch only) ---------------------------------------------
class _Enc(dict):
    def to(self, _device):
        return self


def _scripted_llm(script, eos=99, gen_eos=3, tags=None):
    """A LocalLLM whose 'model' emits the token ids in `script`, one per step."""
    torch = pytest.importorskip("torch")
    from types import SimpleNamespace

    from pramana.llm import LocalLLM
    vocab = 300
    step = {"i": 0}

    class Body(torch.nn.Module):
        def forward(self, input_ids=None, use_cache=False, past_key_values=None, return_dict=False):
            return SimpleNamespace(last_hidden_state=torch.zeros(1, input_ids.shape[1], 4), past_key_values=0)

    class Head(torch.nn.Module):
        def forward(self, h):
            t = script[min(step["i"], len(script) - 1)]
            step["i"] += 1
            out = torch.zeros(h.shape[0], vocab)
            out[:, t] = 1000.0
            return out

    class Model(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.model, self.lm_head = Body(), Head()
            self.generation_config = SimpleNamespace(eos_token_id=gen_eos)
            self.device = "cpu"

    tags = tags or {"</s>": 3, "<user>": 201, "<context>": 200, "</actual_response>": eos}

    class Tok:
        eos_token_id, pad_token_id, unk_token_id = eos, 3, 1

        def __call__(self, text, return_tensors=None):
            return _Enc(input_ids=torch.tensor([[5, 6, 7]]))

        def convert_tokens_to_ids(self, t):
            return tags.get(t, self.unk_token_id)

        def decode(self, ids, skip_special_tokens=False):
            special = set(tags.values())
            return " ".join(f"w{i}" for i in ids if not (skip_special_tokens and i in special))

    llm = LocalLLM.__new__(LocalLLM)
    llm.model, llm.tok, llm._torch, llm.device = Model(), Tok(), torch, "cpu"
    llm.s = get_settings(max_new_tokens=50, context_tokens=2048)
    llm._tok_lock = threading.Lock()
    return llm, step


def test_generation_stops_at_the_models_own_end_token_and_drops_the_rest():
    """generation_config ends on </s> (3), the tokenizer's eos is </actual_response>: the loop only knew the latter
    and ran to max_new_tokens, keeping whatever came after </s>."""
    llm, step = _scripted_llm([10, 11, 3, 12, 13])
    assert llm.generate("q") == "w10 w11"
    assert step["i"] == 3


def test_an_invented_next_turn_is_cut_off():
    """<user> is a special token: decode(skip_special_tokens=True) removed it, so clean_reply could not cut there and
    the model's invented next question was kept in the answer."""
    llm, _ = _scripted_llm([10, 11, 201, 12, 13])
    assert llm.generate("q") == "w10 w11"


def test_max_new_tokens_is_respected_without_an_extra_forward_pass():
    llm, step = _scripted_llm([10, 11, 12, 13, 14, 15, 16])
    assert llm.generate("q", max_new_tokens=4) == "w10 w11 w12 w13"


def test_out_of_gpu_memory_does_not_switch_off_the_fast_loop_for_good():
    """One OOM (a long prompt) disabled the KV-cache loop for the rest of the demo and fell back to generate(),
    which needs more memory."""
    torch = pytest.importorskip("torch")
    llm, step = _scripted_llm([10, 3])
    real = llm.model.model.forward
    calls = {"n": 0}

    def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise torch.cuda.OutOfMemoryError("CUDA out of memory. Tried to allocate 1 GiB")
        return real(*a, **k)
    llm.model.model.forward = flaky
    with pytest.raises(RuntimeError):
        llm.generate("q")
    assert getattr(llm, "_lean_cache_ok", True) is True
    step["i"] = 0
    assert llm.generate("q") == "w10"


# ---- llm.py: RemoteLLM ----------------------------------------------------------------------------------------
def test_an_unreachable_worker_fails_fast_after_the_first_try(monkeypatch):
    """One answer calls the worker many times (safety, token counts, one call per passage); with the tunnel down
    each call waited for the full timeout."""
    import urllib.request

    from pramana.llm import RemoteLLM
    tries = []

    def refuse(req, timeout=None):
        tries.append(timeout)
        raise urllib.error.URLError(TimeoutError("timed out"))
    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    r = RemoteLLM(get_settings(llm="remote", remote_url="http://127.0.0.1:9"))
    with pytest.raises(OSError):
        r.generate("TASK: answer\nq")
    assert r.count_tokens("hello") > 0             # estimated, at once
    with pytest.raises(OSError):
        r.generate("TASK: answer\nq")
    assert len(tries) == 1
    r._down_until = 0                              # after DOWN_SECONDS it tries again
    r.count_tokens("hello")
    assert len(tries) == 2 and tries[1] <= RemoteLLM.COUNT_TIMEOUT


def test_a_worker_http_error_does_not_mark_it_down(monkeypatch):
    import io
    import urllib.request

    from pramana.llm import RemoteLLM

    def err(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 500, "boom", {}, io.BytesIO(b"{}"))
    monkeypatch.setattr(urllib.request, "urlopen", err)
    r = RemoteLLM(get_settings(llm="remote", remote_url="http://127.0.0.1:9"))
    with pytest.raises(urllib.error.HTTPError):
        r.generate("x")
    assert r._down_until == 0


# ---- config.py ------------------------------------------------------------------------------------------------
def test_dotenv_inline_comments_export_and_quotes(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text("export PRAMANA_LLM=remote   # GPU laptop\nPRAMANA_REMOTE_TOKEN='a#b c'\n"
                 "PRAMANA_DEVICE=\"cuda\"\nPRAMANA_HINDI=direct#nospace\n", encoding="utf-8")
    REAL_LOAD_DOTENV(f)
    s = get_settings()
    assert s.llm == "remote" and s.remote_token == "a#b c" and s.device == "cuda"
    assert s.hindi == "direct#nospace"


def test_settings_ignore_stray_spaces(monkeypatch):
    monkeypatch.setenv("PRAMANA_LLM", " mock ")
    from pramana.llm import make_llm
    assert make_llm(get_settings()).name == "mock"


# ---- worker.py ------------------------------------------------------------------------------------------------
def test_worker_answers_busy_instead_of_queueing_for_ever(monkeypatch):
    import urllib.request

    from pramana import worker
    from pramana.llm import MockLLM
    gate = threading.Event()

    class Slow(MockLLM):
        def generate(self, *a, **k):
            gate.wait(10)
            return "ok"
    monkeypatch.setattr(worker, "QUEUE_SECONDS", 0.3)
    srv = worker.make_server(Slow(), "127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/generate"

    def post():
        req = urllib.request.Request(url, data=b'{"prompt": "x"}', headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code
    first = []
    t = threading.Thread(target=lambda: first.append(post()))
    t.start()
    time.sleep(0.2)
    try:
        assert post() == 503
    finally:
        gate.set()
        t.join(15)
        srv.shutdown()
    assert first == [200]


# ---- eval/run_eval.py -----------------------------------------------------------------------------------------
def test_eval_run_survives_a_question_that_crashes(tmp_path, monkeypatch):
    import sys
    sys.path.insert(0, str(config.ROOT / "eval"))
    import run_eval
    import pramana.pipeline as pl
    qs = tmp_path / "q.csv"
    qs.write_text("qid,set,question,expected_warning,note\nX1,dev,first,,\nX2,dev,second,,\n", encoding="utf-8")

    def system(q, llm):
        if q == "first":
            raise ValueError("translation failed")
        return {"answer": "a", "verified": [], "unverified": [], "evidence": [], "warnings": [], "emergency": False,
                "seconds": 0.1}
    monkeypatch.setattr(run_eval, "RESULTS", tmp_path / "res")
    monkeypatch.setattr(run_eval, "SYSTEMS", {"A": system})
    monkeypatch.setattr(run_eval, "synonym_gain", lambda qs: [])
    monkeypatch.setattr(pl, "warm_up", lambda: 0.0)
    run_eval.main(["--systems", "A", "--questions", str(qs)])
    run = next((tmp_path / "res").iterdir())
    failed = (run / "failed.csv").read_text(encoding="utf-8")
    assert "X1" in failed and "translation failed" in failed
    assert "X2" in (run / "answers.csv").read_text(encoding="utf-8")
