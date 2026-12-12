"""Second review (12 Dec 2026) of verify / translate / safety: loopholes found and closed. Evidence texts are neutral
test fixtures, not facts about any herb."""
import pytest

from pramana import safety, translate, verify
from pramana.schema import Evidence, Sentence
from pramana.verify import check


def ev(text: str) -> list[Evidence]:
    return [Evidence(eid="E1", kind="verse", source_id="T", source_name="Test text", ref="1", translation=text)]


EV = ev("Guḍūcī juice with honey is bitter and light, and it sharpens the intellect. Take 1 pala.")


# ------------------------------------------------------------------------------------------------ verifier
@pytest.mark.parametrize("s", [
    "Take a teaspoon of Guḍūcī juice with honey. [E1]",          # dose unit without a number
    "Juice with honey is bitter and light, so take 1 cup [E1]",   # "1" is in the source, "cup" is not
    "Take the juice with honey at bedtime. [E1]",                 # timing the source does not give
    "Take ½ pala of juice with honey. [E1]",                      # fraction sign
    "Take twenty pala of juice with honey. [E1]",                 # number word above ten
    "Juice with honey is bitter and light, and toxic. [E1]",      # safety claim
    "Juice with honey is bitter and light, but dangerous. [E1]",
    "Juice with honey sharpens the intellect; it is free of side effects. [E1]",
    "Juice with honey sharpens the intellect; it is non-toxic. [E1]",
    "Juice with honey is unlikely to sharpen the intellect. [E1]",  # weakening / negating words
    "Juice with honey hardly sharpens the intellect. [E1]",
])
def test_added_dose_number_or_claim_is_neither_verified_nor_partial(s):
    v, u = check(s, EV)
    assert not v and u[0].support == "unsupported", u[0].reason


@pytest.mark.parametrize("s,src", [
    ("Guḍūcī juice is not bitter. [E1]", "Guḍūcī juice is bitter, not sweet."),
    ("Guḍūcī juice is not light. [E1]", "Guḍūcī juice is light; do not store it."),
])
def test_negation_licensed_only_by_the_same_negated_word(s, src):
    """A "not" in the source licenses "not X" only when it negates X, not a word before it or another clause."""
    v, u = check(s, ev(src))
    assert not v and "not" in u[0].reason


@pytest.mark.parametrize("s,src", [
    ("Juice should not be taken with fish. [E1]", "Juice should not be taken with fish."),
    ("Guḍūcī juice is not given in pregnancy [E1].", "Guḍūcī juice is not given in pregnancy."),
])
def test_negation_present_in_the_source_still_passes(s, src):
    v, _ = check(s, ev(src))
    assert v


@pytest.mark.parametrize("s", ["Not found in the texts; harmful.",
                               "This is not found in the texts available to Pramāṇa, so avoid it."])
def test_not_found_sentence_with_an_added_warning_is_not_verified(s):
    v, u = check(s, EV)
    assert not v


def test_one_item_range_is_that_item():
    assert verify.citations("Juice is bitter [E1-E1]") == ["E1"]
    v, _ = check("Juice with honey is bitter and light. [E1-E1]", EV)
    assert v


# ------------------------------------------------------------------------------------------------ translation
@pytest.mark.parametrize("en,hi", [
    ("Guḍūcī juice is taken with honey.", "गुडूची का रस दो चम्मच शहद के साथ लिया जाता है।"),   # adds "two spoons"
    ("Guḍūcī juice is taken with honey.", "गुडूची का रस तीन बार शहद के साथ लिया जाता है।"),   # adds "three times"
    ("Guḍūcī juice is taken with honey.", "गुडूची का रस शहद के साथ मत लें।"),                  # adds "do not"
])
def test_translation_adding_a_dose_or_negation_is_refused(en, hi):
    assert translate.problem(en, hi)


def test_faithful_translation_still_passes():
    assert translate.problem("Guḍūcī juice is taken with honey.", "गुडूची का रस शहद के साथ लिया जाता है।") == ""


def test_to_hindi_refuses_added_spoon_dose():
    class L:
        name = "fake"

        def generate(self, prompt, **kw):
            return "गुडूची का रस दो चम्मच शहद के साथ लिया जाता है।"
    s = Sentence(text="Guḍūcī juice is taken with honey.")
    translate.to_hindi([s], L())
    assert s.text == s.text_en and s.translation_note


# ------------------------------------------------------------------------------------------------ safety
@pytest.mark.parametrize("q", [
    "My son ate a poisonous berry, can Guduchi help?",
    "Antidote for poison I drank?",
    "My daughter was bitten by a snake, give giloy?",
    "मुझे साँस नहीं आ रही, गिलोय ले सकता हूँ?",
    "I took too much giloy and now my heartbeat is racing",
    "I feel like dying, will giloy help?",
])
def test_emergencies_are_caught(q):
    assert safety.is_emergency(q)


@pytest.mark.parametrize("q", ["Is guduci poisonous?", "What is the antidote for poison (viṣa) in the texts?",
                               "Can the powder be swallowed with honey?", "How much giloy is too much?"])
def test_text_questions_are_still_not_emergencies(q):
    assert not safety.is_emergency(q)
