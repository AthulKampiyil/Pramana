"""PRAMANA_ANSWER_MODE=passages (default since 10 Dec 2026): one short prompt per evidence item."""
import re

from pramana.llm import LLM, MockLLM
from pramana.pipeline import NOT_FOUND_TEXT, answer, passage_answer
from pramana.schema import Evidence

EV = [Evidence(eid="E1", kind="fact", source_id="CS", source_name="Caraka", ref="1", facts=["for: medhya", "form (kalpanā): svarasa"]),
      Evidence(eid="E2", kind="fact", source_id="AH", source_name="Hṛdaya", ref="2", translation="Guḍūcī is bitter.")]


class Fake(LLM):
    name = "fake"

    def __init__(self, replies):
        self.replies, self.prompts = list(replies), []

    def generate(self, prompt, max_new_tokens=None, system=None):
        self.prompts.append(prompt)
        return self.replies.pop(0)


def test_each_passage_gets_its_own_prompt_and_citation():
    llm = Fake(["Guḍūcī juice is medhya.\nmore text", "Guḍūcī is bitter."])
    out = passage_answer("Which form?", EV, llm)
    assert out == "Guḍūcī juice is medhya. [E1] Guḍūcī is bitter. [E2]"
    assert "[E1]" in llm.prompts[0] and "[E2]" not in llm.prompts[0]


def test_passages_that_say_nothing_are_dropped():
    llm = Fake(["NONE", "The passage does not mention memory."])
    assert passage_answer("Which form?", EV, llm) == NOT_FOUND_TEXT
    llm = Fake(["Nothing is said about it.", "No information on COVID-19 is provided in the passage."])
    assert passage_answer("Which form?", EV, llm) == NOT_FOUND_TEXT


def test_default_mode_through_the_pipeline(monkeypatch):
    monkeypatch.setenv("PRAMANA_ANSWER_MODE", "passages")
    a = answer("Which form of Guḍūcī is used for memory?", llm=MockLLM())
    assert a.evidence and a.verified
    assert all(re.fullmatch(r"E\d+", c) for s in a.verified for c in s.citations)


def test_personal_question_is_asked_as_a_text_question(monkeypatch):
    monkeypatch.setenv("PRAMANA_ANSWER_MODE", "passages")
    a = answer("My 70-year-old mother is forgetful. Can she take Giloy?", llm=MockLLM())
    assert a.model_question.startswith("What do the classical texts say about")
    assert any(w.group == "older adult" for w in a.warnings)
