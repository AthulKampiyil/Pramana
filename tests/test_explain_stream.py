"""Explanations for readers (why / matched / missing) and the streaming answer (10 Dec 2026)."""
import json

from pramana.llm import MockLLM
from pramana.pipeline import answer
from pramana.schema import Evidence, Sentence
from pramana.verify import check, explain, match_detail

EV = [Evidence(eid="E1", kind="verse", source_id="DhN", source_name="Dhanvantari", ref="1",
               text_iast="guḍūcī svarase tiktā medhyā", translation="Guḍūcī juice is bitter and medhya.")]


def test_verified_sentence_names_its_matching_words():
    v, _ = check("Guḍūcī juice is bitter. [E1]", EV)
    assert v and "E1" in v[0].why
    assert {"juice", "bitter"} <= {w.lower() for w in v[0].matched}


def test_unverified_sentence_says_why_in_plain_words():
    _, u = check("Guḍūcī juice cures dementia in children. [E1]", EV)
    assert u and u[0].why.startswith("It claims")
    _, u = check("Guḍūcī powder strengthens bones and teeth quickly. [E1]", EV)
    assert u and "Not found there" in u[0].why and "bones" in u[0].missing
    _, u = check("Guḍūcī is bitter. [E7]", EV)
    assert "E7" in u[0].why


def test_number_and_negation_reasons():
    _, u = check("Take 250 mg of Guḍūcī juice. [E1]", EV)
    assert "number" in u[0].why and "250" in u[0].why
    _, u = check("Guḍūcī juice is not bitter. [E1]", EV)
    assert "'not'" in u[0].why


def test_source_describing_words_are_ignored_after_folding():
    matched, missing = match_detail("The verse described Guḍūcī juice as bitter.", EV)
    assert "described" not in missing


def test_explain_fills_old_cached_sentences_without_changing_the_verdict():
    s = Sentence(text="Guḍūcī juice is bitter.", citations=["E1"], verified=True, cited_by="model")
    explain([s], EV)
    assert s.verified and s.why and s.matched


def test_pipeline_streams_start_progress_and_sentences(monkeypatch):
    monkeypatch.setenv("PRAMANA_ANSWER_MODE", "passages")
    events = []
    a = answer("Which form of Guḍūcī is used for memory?", llm=MockLLM(), on_event=lambda k, d: events.append((k, d)))
    kinds = [k for k, _ in events]
    assert kinds[0] == "start" and "progress" in kinds and "sentence" in kinds
    streamed = [d["text"] for k, d in events if k == "sentence"]
    assert set(streamed) == {s.text for s in a.verified + a.unverified}
    assert a.verified and all(s.why for s in a.verified)


def test_stream_endpoint_ends_with_done(monkeypatch):
    monkeypatch.setenv("PRAMANA_MOCK_ANSWERS", "1")
    monkeypatch.setenv("PRAMANA_ANSWER_MODE", "passages")
    from fastapi.testclient import TestClient
    from pramana.api import app
    with TestClient(app) as c:
        lines = [json.loads(x) for x in c.post("/api/ask/stream", json={"question": "What is the rasa of Guḍūcī satva?"}).text.splitlines()]
    assert lines[-1]["type"] == "done" and "verified" in lines[-1]["data"]
    assert [x["type"] for x in lines].count("done") == 1


def test_stream_endpoint_without_a_model_sends_sources_only():
    from fastapi.testclient import TestClient
    from pramana.api import app
    with TestClient(app) as c:
        lines = [json.loads(x) for x in c.post("/api/ask/stream", json={"question": "What is the rasa of Guḍūcī satva?"}).text.splitlines()]
    assert len(lines) == 1 and lines[0]["data"]["evidence_only"]


class _Slow(MockLLM):
    """Mock that 'takes' 100 s per passage by moving the clock the pipeline reads."""
    def __init__(self, clock):
        self.clock = clock

    def generate(self, prompt, max_new_tokens=None, system=None):
        if prompt.startswith("TASK: passage"):
            self.clock[0] += 100
        return super().generate(prompt, max_new_tokens, system)


def test_time_limit_keeps_the_sentences_written_so_far(monkeypatch):
    import pramana.pipeline as P
    clock = [1000.0]
    monkeypatch.setattr(P.time, "time", lambda: clock[0])
    monkeypatch.setenv("PRAMANA_ANSWER_MODE", "passages")
    monkeypatch.setenv("PRAMANA_ANSWER_SECONDS", "150")
    a = P.answer("Which form of Guḍūcī is used for memory?", llm=_Slow(clock))
    assert len(a.verified + a.unverified) == 2 and "limit" in a.notice


def test_cancel_stops_before_the_next_passage(monkeypatch):
    monkeypatch.setenv("PRAMANA_ANSWER_MODE", "passages")
    calls = []
    a = answer("Which form of Guḍūcī is used for memory?", llm=MockLLM(),
               on_event=lambda k, d: calls.append(k), cancel=lambda: calls.count("sentence") >= 1)
    assert len(a.verified + a.unverified) == 1


def test_unreviewed_name_needs_its_own_spelling():
    from pramana.synonyms import _plain
    assert _plain("chinnā") == "chinna" and _plain("China") == "china"
