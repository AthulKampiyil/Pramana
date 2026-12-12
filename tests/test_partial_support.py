"""The "partly supported" label (12 Dec 2026): unverified sentences whose cited source backs a real part of them,
without an added number, dose or claim. It never counts as verified. Evidence text is a test fixture, not a fact."""
from pramana.schema import Evidence, Sentence
from pramana.verify import PARTIAL_MIN, check, explain

EV = [Evidence(eid="E1", kind="verse", source_id="T", source_name="Test text", ref="1",
               translation="Guḍūcī juice is bitter and light, and it sharpens the intellect.")]


def test_verified_sentence_is_graded_verified():
    v, _ = check("Guḍūcī juice is bitter. [E1]", EV)
    assert v[0].support == "verified" and v[0].overlap >= 0.5


def test_paraphrase_with_part_of_its_words_is_partial_and_stays_unverified():
    v, u = check("Guḍūcī juice is bitter and gives calmness and steadiness of thought. [E1]", EV)
    assert not v and u[0].support == "partial"
    assert PARTIAL_MIN <= u[0].overlap < 0.5


def test_added_number_or_claim_is_unsupported_even_with_overlap():
    _, u = check("Guḍūcī juice taken twice daily for three months cures memory loss. [E1]", EV)
    assert u[0].support == "unsupported"


def test_no_overlap_is_unsupported():
    _, u = check("Ashwagandha root powder calms nerves. [E1]", EV)
    assert u[0].support == "unsupported" and u[0].overlap < PARTIAL_MIN


def test_citing_a_missing_source_is_unsupported():
    _, u = check("Guḍūcī juice is bitter and light. [E9]", EV)
    assert u[0].support == "unsupported"


def test_not_found_sentence_is_verified():
    v, _ = check("This is not found in the texts available to Pramāṇa.", EV)
    assert v[0].support == "verified"


def test_cached_sentences_without_a_grade_get_one():
    s = Sentence(text="Guḍūcī juice is bitter and gives calmness and steadiness of thought.", citations=["E1"],
                 verified=False, reason="word overlap 33%", cited_by="model", why="old reason")
    explain([s], EV)
    assert s.support == "partial" and s.why == "old reason"


def test_shortened_source_name_is_not_counted_as_missing_words():
    from pramana.verify import overlap
    ev = [Evidence(eid="E3", kind="fact", source_id="BM", source_name="Bower Manuscript (Nāvanītaka etc.)", ref="742",
                   facts=["for: medhya, rasāyana"])]
    assert overlap("The Bower Manuscript (Nāvanītaka) says Guḍūcī is a medhya rasāyana. [E3]", ev) == 1.0


def test_linking_words_do_not_count_against_a_sentence():
    v, _ = check("Guḍūcī juice is called bitter because it is bitter. [E1]", EV)
    assert v and v[0].support == "verified"


def test_facts_first_switch(monkeypatch):
    from pramana.retrieve import facts_first
    monkeypatch.setenv("PRAMANA_FACTS_FIRST", "0")
    assert not facts_first()
    monkeypatch.setenv("PRAMANA_FACTS_FIRST", "1")
    assert facts_first()
