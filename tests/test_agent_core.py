"""Review of verify / pipeline / safety / translate (10 Dec 2026): one test per bug found and fixed."""
import pytest

from pramana import safety, translate, verify
from pramana.llm import LLM, MockLLM
from pramana.pipeline import NOT_FOUND_TEXT, answer, passage_answer
from pramana.schema import Evidence, Sentence

EV = Evidence(eid="E1", kind="fact", source_id="X", source_name="Bhāvaprakāśa", ref="30",
              translation="Guḍūcī juice is medhya and rasāyana.")


# ------------------------------------------------------------------------------------------------ safety
@pytest.mark.parametrize("q", ["Is Guḍūcī a good fit for memory?", "Is it fit for children?",
                               "Can the powder be swallowed with honey?",
                               "Is Guḍūcī used in children for fever of pitta type?"])
def test_ordinary_questions_are_not_emergencies(q):
    assert not safety.is_emergency(q)


@pytest.mark.parametrize("q", ["My son is having fits", "Is giloy good for headache and fits?", "He got a fit",
                               "My son swallowed rat poison", "I swallowed a lot of pills",
                               "my child has a fever of 104", "My 5-year-old has fever of 104"])
def test_real_emergencies_still_caught(q):
    assert safety.is_emergency(q)


def test_amount_question_gets_the_no_personal_dose_warning():
    _, w = safety.check_input("What amount of Giloy should I take?")
    assert "dose request" in [x.group for x in w]


# ------------------------------------------------------------------------------------------------ verifier
def test_number_equal_to_a_numeric_ref_is_still_an_added_number():
    v, u = verify.check("Take 30 g of Guḍūcī juice as medhya rasāyana [E1]", [EV])
    assert not v and "30" in u[0].why


def test_ref_is_removed_only_as_a_whole_word():
    ev = Evidence(eid="E1", kind="fact", source_id="X", source_name="Caraka", ref="Ci 1.3", translation="x")
    assert "300" in verify.claim_text("Take 300 g as in Ci 1.3.30", [ev])
    assert verify.claim_text("Caraka Ci 1.3 says juice is medhya", [ev]) == "says juice is medhya"
    assert verify.claim_text("Bhāvaprakāśa 30 says juice is medhya", [EV]) == "says juice is medhya"


@pytest.mark.parametrize("s", ["Guḍūcī juice can’t be medhya rasāyana [E1]", "Guḍūcī juice isn’t medhya rasāyana [E1]"])
def test_curly_apostrophe_negation_is_caught(s):
    v, u = verify.check(s, [EV])
    assert not v and "adds" in u[0].why


def test_contraction_found_in_the_source_is_not_an_added_negation():
    ev = Evidence(eid="E1", kind="fact", source_id="X", source_name="S", ref="r",
                  translation="Guḍūcī juice can't be stored for long.")
    assert verify.added_qualifiers("Guḍūcī juice can’t be stored [E1]", [ev]) == []


def test_one_of_is_not_a_number():
    v, _ = verify.check("Guḍūcī juice is one of the medhya rasāyanas [E1]", [EV])
    assert v
    assert "1" in verify._numbers("take one spoon")


def test_hindi_dose_word_gets_the_dose_label():
    assert verify.DOSE_WORDS.search("इसकी मात्रा दो पल है")
    assert verify.DOSE_WORDS.search("मात्रा")


# ------------------------------------------------------------------------------------------------ pipeline
class Fake(LLM):
    name = "fake"

    def __init__(self, replies):
        self.replies = list(replies)

    def generate(self, prompt, max_new_tokens=None, system=None):
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def test_none_with_punctuation_is_dropped():
    assert passage_answer("q", [EV], Fake(["The answer is NONE."])) == NOT_FOUND_TEXT


def test_timings_always_have_total_and_safety():
    a = answer("I have chest pain, can I take Giloy?", llm=MockLLM())
    assert a.emergency and "total" in a.timings and "safety_in" in a.timings
    a = answer("???", llm=MockLLM())
    assert a.not_found and "total" in a.timings and "safety_in" in a.timings


# ------------------------------------------------------------------------------------------------ translate
def test_not_found_with_an_extra_claim_is_translated_not_replaced():
    s = Sentence(text="This is not found in the texts available to Pramāṇa, but it is safe for children.")
    translate.to_hindi([s], Fake(["यह ग्रंथों में नहीं मिला, लेकिन यह बच्चों के लिए सुरक्षित है।"]))
    assert s.text != translate.NOT_FOUND_HI
    plain = Sentence(text=NOT_FOUND_TEXT)
    translate.to_hindi([plain], Fake([]))
    assert plain.text == translate.NOT_FOUND_HI


def test_failed_translation_keeps_the_english():
    s = Sentence(text="Guḍūcī juice is medhya.")
    t = Sentence(text="Guḍūcī is rasāyana.")
    translate.to_hindi([s, t], Fake([RuntimeError("worker down"), "गुडूची रसायन है।"]))
    assert s.text == "Guḍūcī juice is medhya." and "failed" in s.translation_note
    assert t.text == "गुडूची रसायन है।"
