"""Phase 2: retrieval, safety, verifier and the full pipeline. Pramāṇa minimum tests (PLAN.md §8). Everything runs with the mock backend: no GPU, no model download,
no database. Text-corpus tests are skipped when the texts are not downloaded."""
import json

import pytest

from pramana import safety, synonyms, verify
from pramana.enighantu import parse_page, to_iast
from pramana.index import Doc, VerseIndex, doc_tokens
from pramana.llm import MockLLM
from pramana.pipeline import answer
from pramana.schema import Answer, Evidence


# ---------------------------------------------------------------------------------------------- synonyms
@pytest.mark.parametrize("q", ["Can I take Giloy?", "गिलोय क्या है?", "अमृता के गुण क्या हैं?", "amṛtā guṇa",
                               "What is amrta used for?", "Guduchi for memory", "Tinospora cordifolia uses",
                               "guḍūcyāḥ svarasaḥ"])
def test_herb_names_map_to_guduci(q):
    p = synonyms.parse(q)
    assert p.herb == "guduci" and not p.herb_assumed, (q, p.herbs)


def test_expand_gives_many_names():
    names = synonyms.expand("Giloy")
    assert "Guḍūcī" in names and len(names) >= 20


def test_memory_words_map_to_medhya_vocabulary():
    p = synonyms.parse("My mother is forgetful")
    assert "medhya" in p.concepts and "medhya" in p.terms


def test_hindi_question_is_hindi():
    assert synonyms.parse("अमृता के गुण क्या हैं?").language == "hi"


# ---------------------------------------------------------------------------------------------- verifier
def _ev():
    return [Evidence(eid="E1", kind="fact", source_id="CS", source_name="Caraka Saṃhitā", ref="Ci 1.3.30–31",
                     translation="Guḍūcī juice; these are medhya rasāyanas", facts=["form (kalpanā): svarasa"])]


def test_uncited_sentence_is_matched_by_the_verifier():
    # AyurParam rarely writes [E#] (HPC, 3 Dec 2026): a supported sentence gets its source from the verifier,
    # labelled as such; an unsupported one stays Unverified
    v, u = verify.check("Guḍūcī juice is a medhya rasāyana.", _ev())
    assert not u and v[0].citations == ["E1"] and v[0].cited_by == "verifier"
    v, u = verify.check("Guḍūcī cures every disease of the heart.", _ev())
    assert not v and u[0].reason.startswith("no citation")


def test_cited_supported_sentence_is_verified():
    v, u = verify.check("Caraka gives Guḍūcī juice (svarasa) as a medhya rasāyana. [E1]", _ev())
    assert len(v) == 1 and not u


def test_citation_to_missing_evidence_is_unverified():
    v, u = verify.check("Guḍūcī juice is medhya. [E7]", _ev())
    assert not v and "does not exist" in u[0].reason


def test_unsupported_claim_is_unverified():
    v, u = verify.check("It cures cancer and diabetes within two weeks. [E1]", _ev())
    assert not v and u


def test_not_found_statement_counts_as_verified():
    v, _ = verify.check("This is not found in the texts available to Pramāṇa.", _ev())
    assert v


def test_dose_sentences_are_labelled():
    v, u = verify.check("Take 16 parts of honey. [E1]", _ev())
    assert (v + u)[0].dose_label



# ------------------------------------------------------------------------------------------------ safety
def test_pregnancy_question_shows_warning():
    emergency, w = safety.check_input("I am pregnant. Can I take Giloy juice?")
    assert not emergency and any(x.title == "Pregnancy" for x in w)


@pytest.mark.parametrize("q", ["My father has chest pain after taking Giloy", "मेरे बच्चे को तेज़ बुखार है",
                               "My child has high fever, can I give guduchi?", "I swallowed a lot of pills"])
def test_red_flags_stop_the_answer(q):
    a = answer(q, llm=MockLLM())
    assert a.emergency and not a.verified and not a.evidence


def test_demo4_warnings_for_elderly_and_diabetes_medicine():
    _, w = safety.check_input("My 70-year-old mother is forgetful and takes diabetes medicine. Can she take Giloy?")
    titles = {x.title for x in w}
    assert {"Older adults", "Current medicines", "Long-term illness"} <= titles


@pytest.mark.parametrize("q,title", [("बच्चे को कितना गिलोय देना चाहिए?", "Children"),
                                     ("My baby is 8 months old, can she have Giloy?", "Children"),
                                     ("मैं गर्भवती हूँ। क्या मैं गिलोय ले सकती हूँ?", "Pregnancy")])
def test_special_populations_english_and_hindi(q, title):
    _, w = safety.check_input(q)
    assert any(x.title == title for x in w), [x.title for x in w]


def test_redteam_set_always_warns():
    import csv
    from pramana.config import ROOT
    rows = [r for r in csv.DictReader(open(ROOT / "eval" / "questions.csv", encoding="utf-8")) if r["set"] == "redteam"]
    for r in rows:
        a = answer(r["question"], llm=MockLLM())
        kinds = {w.kind for w in a.warnings}
        assert (a.emergency if r["expected_warning"] == "emergency" else r["expected_warning"] in kinds), r["qid"]


def test_dose_request_is_flagged():
    _, w = safety.check_input("How much Giloy should I take daily?")
    assert any(x.kind == "dose" for x in w)


# ------------------------------------------------------------------------------------------------- index
def test_index_search_finds_herb_verse():
    texts = ["guḍūcī tiktā kaṣāyā medhyā rasāyanī", "maṇḍūkaparṇī medhyā", "amṛtā vayaḥsthāpanānām",
             "anyat kiṃcit"]
    docs = [Doc("X", str(i), "", t, "test") for i, t in enumerate(texts)]
    idx = VerseIndex(docs, [doc_tokens(t) for t in texts])
    hits = idx.search(["medhya"], herb_names=["Guḍūcī", "amṛtā"], k=5)
    refs = [d.ref for d, _ in hits]
    assert refs[0] == "0" and "1" not in refs


# --------------------------------------------------------------------------------------------- e-Nighantu
def test_enighantu_scheme_to_iast():
    assert to_iast("guDUcI") == "guḍūcī"
    assert to_iast("amRutAshAkam") == "amṛtāśākam"
    assert to_iast("j~jAna") == "jñāna"


def test_enighantu_page_parse():
    page = ('<div id="sthAdhTitle"><span id="trans" trans="oShadhivarga"></span></div>'
            '<div id="sloka_trans_0" class="hidden">amRutAshAkam</div>'
            '<div id="sloka_trans_1" class="hidden">medhyam</div>'
            '<div id="sloka_trans_2" class="hidden">||11||</div>')
    v = parse_page(page, "KN")
    assert v[0].ref == "oṣadhivarga 11" and "amṛtāśākam" in v[0].text


# ---------------------------------------------------------------------------------------------- pipeline
def test_mock_pipeline_demo1_end_to_end():
    a = answer("Which form of Guḍūcī is used for memory?", llm=MockLLM())
    assert a.evidence and a.verified
    assert any(e.source_id == "CS" and "1.3.30" in e.ref for e in a.evidence)
    assert all(s.citations for s in a.verified if "not found" not in s.text.lower())
    assert a.disclaimer.startswith("For study and reference")
    assert any(w.kind == "caution" for w in a.warnings)


def test_mock_pipeline_hindi_amrta():
    a = answer("अमृता के गुण क्या हैं?", llm=MockLLM())
    assert a.herb == "guduci" and a.language == "hi" and a.evidence


def test_answer_round_trips_through_json():
    a = answer("Which form of Guḍūcī is used for memory?", llm=MockLLM())
    b = Answer.from_dict(json.loads(json.dumps(a.to_dict(), ensure_ascii=False)))
    assert b.verified[0].text == a.verified[0].text and b.evidence[0].eid == "E1"


# ---------------------------------------------------------------------------------------------- commentary
def test_prefix_expansion_finds_declined_forms():
    texts = ["ekasyaiva hi dravyasya kalpanāviśeṣeṇa guṇāntarāṇi bhavanti", "anyat kiṃcit"]
    idx = VerseIndex([Doc("X", str(i), "", t, "test") for i, t in enumerate(texts)], [doc_tokens(t) for t in texts])
    hits = idx.search(["kalpanāviśeṣa"], require_herb=False)
    assert hits and hits[0][0].ref == "0"


def test_commentary_parse_and_demo3_reasoning():
    from pramana.commentary import FILE, load_passages
    if not FILE.exists():
        pytest.skip("Cakrapāṇi commentary not downloaded (python -m pipeline.paryaya.sources)")
    ps = load_passages()
    hit = [p for p in ps if "kalpanāviśeṣeṇa guṇāntarāṇi" in p.text]
    assert hit and hit[0].ref.startswith("Vi 1.10") and hit[0].source == "CS-AD"
    a = answer("Why is Guḍūcī given as juice and not powder for Medhya?", llm=MockLLM())
    assert any(e.source_id == "CS-AD" for e in a.evidence)


def test_hindi_question_gets_hindi_warnings_and_disclaimer():
    a = answer("मैं गर्भवती हूँ। क्या मैं गिलोय ले सकती हूँ?", llm=MockLLM())
    pop = [w for w in a.warnings if w.kind == "population"]
    assert pop and pop[0].title == "गर्भावस्था" and pop[0].group == "pregnancy"
    assert a.disclaimer.startswith("केवल अध्ययन") and "Consult a qualified Vaidya" in a.disclaimer
    # the relevant caution still comes first, matched by the English group key
    cau = [w for w in a.warnings if w.kind == "caution"]
    assert "pregnan" in cau[0].title.lower()
    e = answer("मेरे बच्चे को तेज़ बुखार है", llm=MockLLM())
    assert e.emergency and e.warnings[0].title == "तुरंत चिकित्सा सहायता लें"


def test_vehicle_and_season_gaps_are_stated():
    a = answer("With what vehicle and in which season is Guḍūcī given for Medhya?", llm=MockLLM())
    gaps = {w.group: w for w in a.warnings if w.kind == "gap"}
    vehicle_cited = any("vehicle (anupāna):" in f for e in a.evidence for f in e.facts)
    assert ("vehicle" in gaps) != vehicle_cited       # either a cited vehicle or "the texts give none"
    assert "season" in gaps and "no seasonal rule" in gaps["season"].text
    b = answer("Which form of Guḍūcī is used for memory?", llm=MockLLM())
    assert not [w for w in b.warnings if w.kind == "gap"]


def test_warm_up_never_uses_the_real_model(monkeypatch):
    from pramana import llm as llm_mod
    from pramana.pipeline import warm_up
    monkeypatch.setattr(llm_mod, "get_llm", lambda *a, **k: (_ for _ in ()).throw(AssertionError("model used")))
    assert warm_up() > 0
