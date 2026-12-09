"""Phase 1 core: settings, the mock / remote model backends, the HPC worker and the answer cache.
No GPU, model download or database needed."""
import threading
import urllib.error
import urllib.request

import pytest

from pramana import cache
from pramana.config import DISCLAIMER, get_settings
from pramana.llm import MockLLM, RemoteLLM, make_llm
from pramana.schema import Answer, Evidence, Sentence, Warning
from pramana.textutil import fold, split_sentences
from pramana.worker import make_server

PROMPT = """TASK: answer
[E1] Caraka Saṃhitā Ci 1.3.30–31 | English: Guḍūcī juice. These are medhya rasāyanas.
     Sanskrit: raso guḍūcyāḥ
Question: x"""


def test_default_settings_are_safe():
    s = get_settings()
    assert s.llm in ("mock", "local", "remote") and s.verify in ("overlap", "llm")
    assert DISCLAIMER == "For study and reference. Consult a qualified Vaidya before any use."


def test_unknown_backend_is_rejected():
    with pytest.raises(ValueError):
        make_llm(get_settings(llm="gpt"))


def test_mock_answers_only_from_evidence_and_cites():
    out = MockLLM().generate(PROMPT)
    assert "[E1]" in out and "Guḍūcī juice" in out
    assert MockLLM().generate("TASK: answer\nno evidence") =="This is not found in the texts available to Pramāṇa."


def test_fold_and_sentence_split():
    assert fold("Guḍūcī") == fold("Guduchi") == "guduci"
    assert split_sentences("A (verse no. TBD) says x. [E1] B says y. [E2]") ==         ["A (verse no. TBD) says x. [E1]", "B says y. [E2]"]


def test_worker_and_remote_backend_round_trip():
    srv = make_server(MockLLM(), "127.0.0.1", 0, token="t0ken")
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        r = RemoteLLM(get_settings(llm="remote", remote_url=f"http://127.0.0.1:{port}", remote_token="t0ken"))
        assert r.info()["ok"] and r.info()["backend"] == "mock"
        assert "[E1]" in r.generate(PROMPT)
        with pytest.raises(urllib.error.HTTPError):       # no token -> 401
            urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5)
    finally:
        srv.shutdown()


def test_cache_save_and_lookup(tmp_path):
    a = Answer(question="Which form of Guḍūcī is used for memory?",
               verified=[Sentence(text="x", citations=["E1"], verified=True)],
               evidence=[Evidence(eid="E1", kind="fact", source_id="CS", source_name="Caraka", ref="Ci 1.3.30")],
               warnings=[Warning(kind="caution", title="t", text="c")])
    f = tmp_path / "c.json"
    cache.save([a], {"llm": {"backend": "mock"}}, f)
    hit = cache.lookup("  which form of guḍūcī is used for MEMORY? ", f)
    assert hit and hit.from_cache and hit.evidence[0].eid == "E1" and hit.warnings[0].kind == "caution"


def test_demo_questions_file():
    qs = cache.demo_questions()
    assert len(qs) == 5 and all(q["question"] for q in qs)


def test_ayurparam_prompt_format():
    from pramana.llm import clean_reply, format_ayurparam
    from pramana.prompts import answer_prompt, plain_prompt
    ev = [Evidence(eid="E1", kind="fact", source_id="CS", source_name="Caraka", ref="Ci 1.3.30", translation="juice")]
    p = format_ayurparam(answer_prompt("Which form?", ev), system="SYS")
    assert p.startswith("<context> SYS\nNumbered evidence") and p.endswith("<assistant>") and "TASK:" not in p
    # the instructions follow the question in the <user> turn; the citation rule is not inside <context>
    ctx, user = p.split("<user>", 1)
    assert user.lstrip().startswith("Question: Which form?") and "[E1]" in user and "End EVERY" not in ctx
    assert "[E1] Caraka Ci 1.3.30 | English: juice" in p
    assert format_ayurparam(plain_prompt("What is Guḍūcī?")) == "<user> What is Guḍūcī? <assistant>"
    assert clean_reply("Svarasa [E1]. <user> next question") == "Svarasa [E1]."
    # a prompt that already has its own <user> … <assistant> turn is not wrapped a second time
    from pramana.prompts import translate_prompt
    t = format_ayurparam(translate_prompt("It is bitter."))
    assert t.startswith("<user> Translate") and t.endswith("It is bitter. <assistant>")
    assert t.count("<user>") == 1 and t.count("<assistant>") == 1
