"""Citation handling: what counts as a citation, and how untagged sentences are matched or left Unverified.

The real AyurParam (HPC run, 3 Dec 2026) answered without [E#] tags; the mock backend always cites, so these
tests use a fake model that behaves like the real one did.
"""
from pramana.llm import LLM
from pramana.schema import Evidence
from pramana.textutil import split_sentences
from pramana.verify import check, citations

EV = [Evidence(eid=f"E{i}", kind="fact", source_id="CS", source_name="Caraka", ref=f"Ci 1.3.{i}",
               facts=["form (kalpanā): svarasa", "for: medhya"]) for i in (1, 2, 3)]


def test_citation_forms():
    assert citations("svarasa [E1].") == ["E1"]
    assert citations("svarasa (E2).") == ["E2"]
    assert citations("svarasa [E1, E3].") == ["E1", "E3"]
    assert citations("svarasa [E1; E2].") == ["E1", "E2"]
    assert citations("svarasa [E1-E3].") == ["E1", "E2", "E3"]
    assert citations("svarasa [E1–E3].") == ["E1", "E2", "E3"]
    assert citations("svarasa [E1][E2].") == ["E1", "E2"]


def test_not_citations():
    for s in ("svarasa E1.", "svarasa [e1].", "svarasa [1].", "svarasa (Caraka Ci 1.3.30).", "svarasa [E1 and E2]."):
        assert citations(s) == [], s


def test_split_keeps_trailing_citation_forms():
    assert split_sentences("Svarasa is used. (E1) It is medhya. [E1; E2] Done.") == [
        "Svarasa is used. (E1)", "It is medhya. [E1; E2]", "Done."]


class Untagged(LLM):
    """Replies like the real AyurParam did on 3 Dec: a correct statement with no [E#] tag."""
    name = "untagged"

    def generate(self, prompt, max_new_tokens=None, system=None):
        return "The form of Guḍūcī used for memory is svarasa."


def test_untagged_sentence_gets_a_verifier_matched_source():
    verified, unverified = check(Untagged().generate(""), EV)
    assert unverified == [] and verified[0].cited_by == "verifier" and verified[0].citations == ["E1"]
    assert "matched by the verifier" in verified[0].reason


def test_untagged_unsupported_sentence_stays_unverified():
    # what AyurParam really wrote on 3 Dec: forms the evidence never calls medhya; one shared word is not enough
    _, unverified = check("Guḍūcī kalka is medhya. It is also good for the heart and lungs.", EV)
    assert len(unverified) == 2 and all(not s.verified and s.cited_by == "" for s in unverified)


def test_model_citation_is_labelled_as_the_models():
    verified, _ = check("Guḍūcī svarasa is medhya [E2].", EV)
    assert verified[0].cited_by == "model" and verified[0].citations == ["E2"]


def test_repeated_sentences_count_once():
    verified, unverified = check("Svarasa is the form for medhya [E1]. Svarasa is the form for medhya [E1].", EV)
    assert len(verified) + len(unverified) == 1


def test_untagged_model_through_pipeline():
    from pramana.pipeline import answer
    a = answer("Which form of Guḍūcī is used for memory?", llm=Untagged())
    assert a.evidence, "the question should find evidence"
    assert a.verified and all(s.cited_by == "verifier" for s in a.verified)
    assert all(c in {e.eid for e in a.evidence} for s in a.verified for c in s.citations)


def test_range_citation_verifies_against_each_item():
    verified, _ = check("Guḍūcī svarasa is medhya [E1-E2].", EV)
    assert verified and verified[0].citations == ["E1", "E2"]


def test_added_negation_or_restriction_is_unverified():
    # HPC run, 4 Dec 2026: overlap alone passed both of these against sources that never say them
    ev = [Evidence(eid="E1", kind="fact", source_id="AH", source_name="Aṣṭāṅga Hṛdaya", ref="Ut 39.44–45",
                   translation="Yaṣṭīmadhu powder with milk; Guḍūcī juice. [Same effects as Caraka.]",
                   facts=["form (kalpanā): svarasa", "for: medhya"])]
    v, u = check("Powdering it would not be effective for this purpose.", ev)
    assert not v and "adds 'not'" in u[0].reason
    v, u = check("Guḍūcī juice is medhya, but only as juice [E1].", ev)
    assert not v and "only" in u[0].reason and u[0].cited_by == "model"
    v, _ = check("Guḍūcī juice is medhya [E1].", ev)     # the same claim without the restriction still passes
    assert v


def test_negation_present_in_the_source_is_fine():
    ev = [Evidence(eid="E1", kind="fact", source_id="X", source_name="Source", ref="1.1",
                   translation="Guḍūcī juice is not given in pregnancy.")]
    v, _ = check("Guḍūcī juice is not given in pregnancy [E1].", ev)
    assert v


def test_copied_evidence_list_is_not_an_answer():
    text = ("[E1] Caraka Saṃhitā Ci 1.3.30–31 | English: Guḍūcī juice; Śaṅkhapuṣpī paste. "
            "Facts: form (kalpanā): svarasa; for: medhya.")
    v, u = check(text, EV)
    assert not v and all("copies the evidence list" in s.reason for s in u)
