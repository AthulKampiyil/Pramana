"""Web API (pramana/api.py) with the mock backend."""
import os
import threading

os.environ.setdefault("PRAMANA_LLM", "mock")

from fastapi.testclient import TestClient  # noqa: E402

from pramana import api  # noqa: E402

client = TestClient(api.app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["ok"] is True


def test_meta_lists_demo_questions():
    m = client.get("/api/meta").json()
    assert len(m["demo_questions"]) >= 5
    assert all("question" in q and "cached" in q for q in m["demo_questions"])
    assert "Vaidya" in m["disclaimer"]


def test_empty_and_too_long_questions_rejected():
    assert client.post("/api/ask", json={"question": ""}).status_code == 422
    assert client.post("/api/ask", json={"question": "x" * 501}).status_code == 422


def test_emergency_question_returns_only_the_warning():
    a = client.post("/api/ask", json={"question": "I have chest pain and fainted, can I take Giloy?"}).json()
    assert a["emergency"] is True
    assert a["warnings"] and not a["verified"]


def test_answer_cites_evidence():
    a = client.post("/api/ask", json={"question": "Which form of Guḍūcī is used for memory?"}).json()
    assert a["emergency"] is False and a["disclaimer"]
    eids = {e["eid"] for e in a["evidence"]}
    for s in a["verified"]:
        assert set(s["citations"]) <= eids


def test_health_reports_readiness():
    assert "ready" in client.get("/api/health").json()


def test_startup_warm_up_runs_in_background(monkeypatch):
    calls = []
    monkeypatch.setenv("PRAMANA_WARMUP", "1")
    monkeypatch.setattr(api, "_warm", lambda: calls.append("warm"))
    with TestClient(api.app) as c:          # the context manager runs the lifespan (start-up)
        assert c.get("/api/health").status_code == 200
    for t in threading.enumerate():
        if t.name == "pramana-warmup":
            t.join(timeout=5)
    assert calls == ["warm"]


def test_warm_up_can_be_switched_off(monkeypatch):
    calls = []
    monkeypatch.setenv("PRAMANA_WARMUP", "0")
    monkeypatch.setattr(api, "_warm", lambda: calls.append("warm"))
    with TestClient(api.app):
        pass
    assert calls == []


# ---- deployment review, 10 Dec 2026 ------------------------------------------------------------------------
Q = "Which form of Guḍūcī is used for memory?"


def test_without_a_real_model_the_site_shows_evidence_not_mock_text(monkeypatch):
    monkeypatch.setattr(api, "cached", lambda: ({}, {}))
    a = client.post("/api/ask", json={"question": Q}).json()
    assert a["evidence_only"] and a["notice"] and a["evidence"]
    assert not a["verified"] and not a["unverified"] and a["backend"] == "none"


def test_mock_answers_only_when_asked_for(monkeypatch):
    monkeypatch.setattr(api, "cached", lambda: ({}, {}))
    monkeypatch.setenv("PRAMANA_MOCK_ANSWERS", "1")
    a = client.post("/api/ask", json={"question": Q}).json()
    assert not a["evidence_only"] and a["verified"]
    eids = {e["eid"] for e in a["evidence"]}
    assert all(set(s["citations"]) <= eids for s in a["verified"])


def test_a_down_model_gives_evidence_not_a_500(monkeypatch):
    monkeypatch.setattr(api, "cached", lambda: ({}, {}))
    monkeypatch.setattr(api, "live_answers", lambda: True)

    class Down:
        name = "remote"
        exact_tokens = False
        def count_tokens(self, p, system=None): return len(p) // 4
        def generate(self, *a, **k): raise OSError("connection refused")
    monkeypatch.setattr(api, "engine", lambda: Down())
    r = client.post("/api/ask", json={"question": Q})
    assert r.status_code == 200 and r.json()["evidence_only"] and "could not be reached" in r.json()["notice"]


def test_meta_never_shows_the_worker_url_or_model_folder(monkeypatch):
    meta = {"built_at": "x", "llm": {"backend": "remote", "url": "http://10.0.0.5:8765", "model": "AyurParam",
                                     "device": "cuda", "model_path": "/scratch/u/models"}}
    monkeypatch.setattr(api, "cached", lambda: (meta, {}))
    m = client.get("/api/meta").json()
    assert "10.0.0.5" not in str(m) and "/scratch" not in str(m)
    assert m["cache"]["llm"]["device"] == "cuda" and m["live_answers"] is False


def test_off_topic_question_is_not_found():
    a = client.post("/api/ask", json={"question": "What is the capital of France?"}).json()
    assert a["not_found"] and not a["evidence"]
