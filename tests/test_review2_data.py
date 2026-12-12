"""Second review (12 Dec 2026) of retrieval / knowledge-base code: evidence slots, de-duplication, disagreements.
Fixtures use neutral strings only (no Ayurveda content)."""
from pramana import retrieve, synonyms
from pramana.index import Doc, VerseIndex, doc_tokens
from pramana.schema import Evidence


def _fact(src, ref, score, text=""):
    return Evidence(eid="", kind="fact", source_id=src, source_name=src, ref=ref, text_iast=text,
                    facts=[f"f {ref}"], status="draft", score=score)


def _verse(src, ref, score, text):
    return Evidence(eid="", kind="verse", source_id=src, source_name=src, ref=ref, text_iast=text, status="text",
                    score=score)


def _patch(monkeypatch, facts, verses, focus=()):
    monkeypatch.setattr(retrieve, "_fact_groups", lambda q: [_fact(*f) for f in facts])
    monkeypatch.setattr(retrieve, "_verse_hits", lambda q, k: [_verse(*v) for v in verses])
    monkeypatch.setattr(retrieve, "get_embedder", lambda: None)
    monkeypatch.setattr(retrieve, "specific_terms", lambda q: list(focus))


# ------------------------------------------------------------------- reserved verse slot (facts first)
def test_specific_term_slot_is_not_given_to_a_verse_without_the_term(monkeypatch):
    """No indexed verse holds the question's specific word: the slot must not go to a verse that only names the
    herb (seen live: "Is guduchi good for Dāha?" gave a commentary passage without the word, instead of a fact)."""
    facts = [("S", f"{i}.1", 20.0 - i) for i in range(10)]
    _patch(monkeypatch, facts, [("C", "9.9", 1.0, "lorem ipsum dolor sit")], focus=["qwertyword"])
    evs = retrieve.search(synonyms.parse("Guḍūcī for memory"), k=8)
    assert [e.kind for e in evs] == ["fact"] * 8


def test_specific_term_slot_is_kept_when_a_verse_has_the_term(monkeypatch):
    facts = [("S", f"{i}.1", 20.0 - i) for i in range(10)]
    _patch(monkeypatch, facts, [("C", "9.9", 6.0, "lorem qwertywordena ipsum")], focus=["qwertyword"])
    evs = retrieve.search(synonyms.parse("Guḍūcī for memory"), k=8)
    assert [e.kind for e in evs] == ["fact"] * 7 + ["verse"]


# ------------------------------------------------------------------- same verse under another numbering
def test_a_verse_already_quoted_by_a_fact_is_not_repeated_under_another_reference(monkeypatch):
    """The sheet cites a verse as "<chapter> (verse no. TBD)", the GRETIL text numbers it "<chapter> 8": the same
    words must not become two evidence items."""
    quote = "alphaword betaword gammaword deltaword | epsilonword zetaword etaword ||"
    _patch(monkeypatch, [("B", "Chapter A (verse no. TBD)", 9.0, quote)],
           [("B", "book, chapter 8", 5.0, "otherword alphaword betaword gammaword deltaword"),
            ("B", "book, chapter 9", 4.0, "completely different words of another verse here")])
    monkeypatch.setenv("PRAMANA_FACTS_FIRST", "0")
    evs = retrieve.search(synonyms.parse("Guḍūcī for memory"), k=8)
    assert [(e.source_id, e.ref) for e in evs] == [("B", "Chapter A (verse no. TBD)"), ("B", "book, chapter 9")]


# ------------------------------------------------------------------- textless fact gets the indexed verse
def test_a_fact_without_verse_text_shows_the_indexed_verse_of_the_same_reference(monkeypatch):
    """IKS rows carry no verse text (import_iks.py: "the app shows the verse from the local index"); the index
    verse of the same reference was instead dropped as a duplicate, so neither showed the words."""
    rows = [{"_tab": "properties", "source_id": "T", "verse_ref": "Sū 9.9", "property_type": "rasa",
             "value": "v", "status": "draft", "claim_id": "c1"}]

    class KB:
        def rows(self, tab, herb):
            return rows if tab == "properties" else []

        def sources(self):
            return {"T": "Text T"}
    docs = [Doc("T", "Sū 9.9", "Sū 9", "loremword guḍūcī dolorword", "sarit"),
            Doc("T", "Sū 9.10", "Sū 9", "other words", "sarit")]
    idx = VerseIndex(docs, [doc_tokens(d.text) for d in docs])
    monkeypatch.setattr(retrieve, "get_kb", lambda: KB())
    monkeypatch.setattr(retrieve, "get_index", lambda: idx)
    [ev] = retrieve._fact_groups(synonyms.parse("Guḍūcī for memory"))
    assert ev.text_iast == "loremword guḍūcī dolorword" and ev.text_dev
    # a verse of that number that does not name the herb (another edition's numbering) is not attached
    rows[0]["verse_ref"] = "Sū 9.10"
    [ev] = retrieve._fact_groups(synonyms.parse("Guḍūcī for memory"))
    assert ev.text_iast == ""


# ------------------------------------------------------------------- disagreements
def test_a_value_stated_for_a_preparation_does_not_disagree_with_the_plant(monkeypatch):
    rows = [{"source_id": "A", "property_type": "guna", "value": "guru", "plant_part": "",
             "context_kalpana": "svarasa"},
            {"source_id": "B", "property_type": "guna", "value": "laghu", "plant_part": "", "context_kalpana": ""},
            {"source_id": "C", "property_type": "guna", "value": "guru", "plant_part": "", "context_kalpana": ""}]

    class KB:
        def rows(self, tab, herb):
            return rows
    monkeypatch.setattr(retrieve, "get_kb", lambda: KB())
    d = retrieve.disagreements(synonyms.parse("Guḍūcī guṇa"))
    assert [x.values for x in d] == [{"guru": ["C"], "laghu": ["B"]}], d


# ------------------------------------------------------------------- references with doubled digits
def test_verse_numbers_with_a_repeated_digit_are_different_verses():
    """fold() merges doubled letters, so "Sū 4.18" equalled "Sū 4.188" and "Sū 1.1" equalled "Sū 1.11": a real
    verse was dropped as a duplicate of another."""
    from pramana.retrieve import _same
    assert not _same(_fact("CS", "Sū 4.18", 1), _verse("CS", "Sū 4.188", 1, "x"))
    assert not _same(_verse("CS", "Sū 1.1", 1, "x"), _verse("CS", "Sū 1.11", 1, "y"))
    assert _same(_fact("CS", "Sū 4.18", 1), _verse("CS", "Su 4.18", 1, "x"))


def test_index_lookup_does_not_merge_doubled_digits():
    docs = [Doc("T", "1.1", "", "first", "sarit"), Doc("T", "1.11", "", "eleventh", "sarit")]
    idx = VerseIndex(docs, [doc_tokens(d.text) for d in docs])
    assert idx.lookup("T", "1.11").text == "eleventh" and idx.lookup("T", "1.1").text == "first"
    assert idx.lookup("T", "1.111") is None
