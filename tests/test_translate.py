"""Hindi answers: written and verified in English, then translated (decision 6 Dec 2026). Mock backend only."""
import re

import pytest

from pramana import translate
from pramana.config import get_settings
from pramana.llm import MockLLM
from pramana.pipeline import answer
from pramana.schema import Answer, Sentence

HI_Q = "अमृता के गुण क्या हैं?"
NEUTRAL_HI = "यह एक वाक्य है।"   # "This is a sentence." Test text only, not Ayurveda content.


class FakeTranslator(MockLLM):
    """Mock answers and checks; every translate call returns `reply` and is recorded."""

    def __init__(self, reply: str = NEUTRAL_HI):
        self.reply, self.prompts = reply, []

    def generate(self, prompt, max_new_tokens=None, system=None):
        self.prompts.append(prompt)
        if re.search(r"^TASK:\s*translate", prompt, re.M):
            return self.reply
        return super().generate(prompt, max_new_tokens, system)


def answer_prompts(llm):
    return [p for p in llm.prompts if p.startswith("TASK: answer")]


def test_hindi_question_is_answered_in_english_then_translated():
    llm = FakeTranslator()
    a = answer(HI_Q, llm=llm)
    sents = a.verified + a.unverified
    assert a.language == "hi" and a.hindi_mode == "translate" and sents
    assert "Answer in English." in answer_prompts(llm)[0]
    assert all(s.text == NEUTRAL_HI and s.text_en and s.text_en != s.text for s in sents)
    assert "translate" in a.timings
    b = Answer.from_dict(a.to_dict())
    assert (b.verified + b.unverified)[0].text_en == sents[0].text_en


def test_verification_uses_the_english_not_the_translation():
    llm = FakeTranslator()
    hi = answer(HI_Q, llm=llm)
    sents = hi.verified + hi.unverified
    # the verifier matched the English words: with the Hindi it would have found no overlap at all
    assert sents and all("overlap" in s.reason for s in sents)
    assert all(s.text_en.startswith("According to") for s in sents)


def test_english_question_is_not_translated():
    llm = FakeTranslator()
    a = answer("Which form of Guḍūcī is used for memory?", llm=llm)
    assert a.hindi_mode == "" and not any(p.startswith("TASK: translate") for p in llm.prompts)
    assert all(not s.text_en for s in a.verified + a.unverified)


def test_direct_mode_keeps_the_old_behaviour(monkeypatch):
    monkeypatch.setenv("PRAMANA_HINDI", "direct")
    assert get_settings().hindi == "direct"
    llm = FakeTranslator()
    a = answer(HI_Q, llm=llm)
    assert a.hindi_mode == "direct" and "Answer in Hindi" in answer_prompts(llm)[0]
    assert not any(p.startswith("TASK: translate") for p in llm.prompts)


def test_mock_backend_cannot_translate_so_english_is_shown():
    a = answer(HI_Q, llm=MockLLM())
    s = (a.verified + a.unverified)[0]
    assert s.text == s.text_en and "not in Hindi" in s.translation_note


@pytest.mark.parametrize("english,hindi,why", [
    ("Guḍūcī juice is used.", "", "no translation"),
    ("Guḍūcī juice is used.", "Guḍūcī juice is used.", "not in Hindi"),
    ("Guḍūcī juice is used.", "गुडूची का रस 10 ग्राम लें।", "adds the number"),
    ("Guḍūcī juice is used.", "गुडूची का रस १० ग्राम लें।", "adds the number"),
    ("Guḍūcī juice is used.", "गुडूची का रस उपयोग नहीं होता।", "negation"),
    ("Guḍūcī juice is used.", "रस " * 40, "much longer"),
])
def test_translation_guards(english, hindi, why):
    assert why in translate.problem(english, hindi)


def test_guards_allow_numbers_and_negations_the_english_has():
    assert translate.problem("Two parts are taken.", "2 भाग लिए जाते हैं।") == "the translation adds the number(s) 2"
    assert translate.problem("Take 2 parts.", "2 भाग लें।") == ""
    assert translate.problem("It is not given in pregnancy.", "यह गर्भावस्था में नहीं दिया जाता।") == ""


def test_not_found_gets_fixed_hindi_without_a_model_call():
    llm = FakeTranslator("should not be used")
    s = Sentence(text="This is not found in the texts available to Pramāṇa.")
    translate.to_hindi([s], llm)
    assert s.text == translate.NOT_FOUND_HI and s.text_en.startswith("This is not found") and not llm.prompts


def test_reply_label_and_extra_lines_are_dropped():
    assert translate.clean("Hindi: यह एक वाक्य है।\nExplanation: …") == "यह एक वाक्य है।"
