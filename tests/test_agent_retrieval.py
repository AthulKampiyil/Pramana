"""Retrieval-side review (10 Dec 2026): question parsing, evidence merging, index cache and the Neo4j fallback.
Each test reproduces one bug found in the review. No database, no model, no network; the tests that need the
downloaded texts skip when they are absent (CI)."""
import threading
import time
import unicodedata

import pytest

from pramana import synonyms
from pramana.schema import Evidence


# ------------------------------------------------------------------------------------------ question parsing
@pytest.mark.parametrize("q,absent", [
    ("Is Giloy good for spiritual information?", {"form", "season"}),   # 'form' inside information, 'rtu' in spiritual
    ("Is there an interaction of Giloy with my tablets?", {"properties"}),   # 'action' inside interaction
    ("Please remind me what Giloy is", {"medhya"}),                    # 'mind' inside remind
    ("आयुर्वेद में गिलोय क्या है?", {"rasayana"}),                         # 'आयु' inside आयुर्वेद
    ("गिलोय रसायन है?", {"form"}),                                       # 'रस' (juice) inside रसायन
])
def test_concept_words_match_whole_words_not_inside_other_words(q, absent):
    assert not absent & set(synonyms.parse(q).concepts), synonyms.parse(q).concepts


@pytest.mark.parametrize("q,concept", [
    ("Which form of Guḍūcī is used for memory?", "form"), ("Which form of Guḍūcī is used for memory?", "medhya"),
    ("गिलोय का रस", "form"), ("गिलोय की याददाश्त", "medhya"), ("Giloy for the elderly", "rasayana"),
    ("Giloy aur yaad", "medhya"), ("Giloy se dimag", "medhya"),
])
def test_concept_words_still_match_at_the_start_of_a_word(q, concept):
    assert concept in synonyms.parse(q).concepts


@pytest.mark.parametrize("q", ["Does the vaccine help memory?", "My seat is vacant, what helps memory?"])
def test_english_words_are_not_read_as_herb_names(q):
    p = synonyms.parse(q)        # 'vaccine' / 'vacant' are not declined forms of Vacā
    assert p.herb == "guduci" and p.herb_assumed, p.herbs


@pytest.mark.parametrize("q", ["guḍūcyāḥ svarasaḥ", "amṛtāyāḥ guṇāḥ", "Guḍūcyādi kvātha"])
def test_declined_sanskrit_names_still_name_the_herb(q):
    p = synonyms.parse(q)
    assert p.herb == "guduci" and not p.herb_assumed


def test_a_declined_herb_name_is_not_a_specific_search_term():
    from pramana.retrieve import specific_terms
    p = synonyms.parse("guḍūcyāḥ svarasaḥ for memory")
    assert not any(t.startswith("guḍūc") for t in p.terms), p.terms
    assert not any(t.startswith("guḍūc") for t in specific_terms(p))


# ------------------------------------------------------------------------------------------ evidence merging
def _ev(kind, src, ref, score):
    return Evidence(eid="", kind=kind, source_id=src, source_name=src, ref=ref, text_iast="x", status="text",
                    score=score)


def test_the_same_verse_is_not_given_twice_as_a_range_and_as_a_single_verse(monkeypatch):
    from pramana import retrieve
    verses = [_ev("verse", "CS", "Ci 1.3.30–31", 9.0), _ev("verse", "CS", "Ci 1.3.30", 8.0),
              _ev("verse", "CS", "Ci 1.3.31", 7.0), _ev("verse", "AH", "Ut 39.44", 6.0)]
    monkeypatch.setattr(retrieve, "_fact_groups", lambda q: [])
    monkeypatch.setattr(retrieve, "_verse_hits", lambda q, k: list(verses))
    monkeypatch.setattr(retrieve, "get_embedder", lambda: None)
    evs = retrieve.search(synonyms.parse("Guḍūcī for memory"), k=8)
    assert [(e.source_id, e.ref) for e in evs] == [("CS", "Ci 1.3.30–31"), ("AH", "Ut 39.44")]
    assert [e.eid for e in evs] == ["E1", "E2"]


@pytest.mark.parametrize("a,b", [("Ci 1.3.30–31", "Ci 1.3.30-31"), ("Ci 1.3.30—31", "Ci 1.3.31"),
                                 ("Ci 1.3.30-31", "Ci 1.3.31-32")])
def test_verse_ranges_match_whatever_dash_is_used(a, b):
    from pramana.retrieve import _same
    assert _same(_ev("fact", "CS", a, 1), _ev("verse", "CS", b, 1))


def test_different_verses_are_not_merged():
    from pramana.retrieve import _same
    assert not _same(_ev("fact", "CS", "Ci 1.3.30–31", 1), _ev("verse", "CS", "Ci 1.3.32", 1))
    assert not _same(_ev("fact", "CS", "Ci 1.3.30–31", 1), _ev("verse", "CS", "Ci 1.4.30", 1))
    assert not _same(_ev("fact", "CS", "Ci 1.3.30", 1), _ev("verse", "AH", "Ci 1.3.30", 1))


def test_disagreements_ignore_unicode_normalisation(monkeypatch):
    from pramana import retrieve
    nfd = lambda s: unicodedata.normalize("NFD", s)   # noqa: E731
    rows = [{"source_id": "A", "property_type": "virya", "value": nfd("śīta"), "plant_part": ""},
            {"source_id": "B", "property_type": "virya", "value": "uṣṇa", "plant_part": ""}]

    class KB:
        def rows(self, tab, herb):
            return rows
    monkeypatch.setattr(retrieve, "get_kb", lambda: KB())
    d = retrieve.disagreements(synonyms.parse("Guḍūcī vīrya"))
    assert len(d) == 1 and d[0].property_type == "virya", d


# ------------------------------------------------------------------------------------------ verse index cache
def test_index_is_built_once_when_threads_ask_at_the_same_time(monkeypatch, tmp_path):
    from pramana import index
    monkeypatch.setattr(index, "INDEX_DIR", tmp_path)
    monkeypatch.setattr(index, "INDEX_FILE", tmp_path / "verses.pkl")
    monkeypatch.setattr(index, "SOURCES_DIR", tmp_path / "src")
    index.get_index.cache_clear()
    builds = []

    def slow_build(**k):
        builds.append(1)
        time.sleep(0.3)
        return index.VerseIndex([], [])
    monkeypatch.setattr(index, "build", slow_build)
    got = []
    ts = [threading.Thread(target=lambda: got.append(index.get_index())) for _ in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    index.get_index.cache_clear()
    assert len(builds) == 1 and len(got) == 4 and all(g is got[0] for g in got)


def test_two_builds_at_once_do_not_share_a_temporary_file(monkeypatch, tmp_path):
    from pramana import index
    monkeypatch.setattr(index, "INDEX_DIR", tmp_path)
    monkeypatch.setattr(index, "INDEX_FILE", tmp_path / "verses.pkl")
    monkeypatch.setattr(index, "SOURCES_DIR", tmp_path / "src")
    monkeypatch.setattr(index, "_corpus_docs", lambda: [])
    monkeypatch.setattr(index, "_enighantu_docs", lambda: [])
    monkeypatch.setattr(index, "_commentary_docs", lambda: [index.Doc("X", str(i), "", "guḍūcī medhya " * 50,
                                                                      "commentary") for i in range(3000)])
    errors = []

    def run():
        try:
            index.build(verbose=False)
        except Exception as e:  # noqa: BLE001
            errors.append(e)
    ts = [threading.Thread(target=run) for _ in range(3)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors, errors
    assert not list(tmp_path.glob("*.tmp"))


# ------------------------------------------------------------------------------------------ Neo4j fallback
class FlakyDriver:
    def __init__(self):
        self.fail, self.calls = True, 0

    def execute_query(self, query, d=None, database_=None, **_):
        self.calls += 1
        if self.fail:
            raise ConnectionError("AuraDB paused")
        return [], None, None


def test_a_paused_database_is_not_asked_again_for_every_tab(monkeypatch):
    from pramana import graph
    from pramana.config import get_settings
    monkeypatch.setattr(graph, "KB_STATUS", {"backend": "neo4j", "reason": "connected"})
    drv = FlakyDriver()
    kb = graph.Neo4jKB(get_settings(), driver=drv)
    for tab in ("prescriptions", "properties", "indications", "synonyms"):
        kb.rows(tab, "guduci")             # one answer reads four tabs
    kb.cautions("guduci")
    assert drv.calls == 1, drv.calls       # not five timeouts in a row
    assert graph.KB_STATUS["backend"] == "sheet"


def test_facts_backend_says_neo4j_again_once_the_database_is_back(monkeypatch):
    from pramana import graph
    from pramana.config import get_settings
    monkeypatch.setattr(graph, "KB_STATUS", {"backend": "neo4j", "reason": "connected"})
    drv = FlakyDriver()
    kb = graph.Neo4jKB(get_settings(), driver=drv)
    monkeypatch.setattr(kb, "RETRY_AFTER", 0.0)
    kb.rows("properties", "guduci")
    assert graph.KB_STATUS["backend"] == "sheet"
    drv.fail = False
    kb.rows("properties", "guduci")
    assert graph.KB_STATUS["backend"] == "neo4j", graph.KB_STATUS


# ------------------------------------------------------------------------------------------ sheet check
def test_a_caution_id_that_is_also_a_claim_id_is_an_error():
    import pandas as pd

    from pipeline import build_kb
    data = build_kb.load_sheet(build_kb.DEFAULT_SHEET)
    claim_id = data["properties"]["claim_id"].iloc[0]
    cols = build_kb.OPTIONAL_TABS["cautions"] + build_kb.WORKFLOW
    row = {c: "" for c in cols}
    row.update(caution_id=claim_id, dravya_id="guduci", caution="test", status="draft")
    data["cautions"] = pd.DataFrame([row], columns=cols)
    errors, _, _ = build_kb.validate(data)
    assert any(claim_id in e and "cautions" in e for e in errors), errors


def test_the_sheet_is_read_in_nfc(tmp_path):
    import pandas as pd

    from pipeline import build_kb
    p = tmp_path / "s.xlsx"
    pd.DataFrame({"value": [unicodedata.normalize("NFD", "uṣṇa")]}).to_excel(p, sheet_name="properties", index=False)
    assert build_kb.load_sheet(p)["properties"]["value"][0] == "uṣṇa"


# ------------------------------------------------------------------------------------------ e-Nighantu fetch
def test_a_failed_chapter_write_leaves_no_file_that_looks_saved(monkeypatch, tmp_path):
    from pramana import enighantu
    monkeypatch.setattr(enighantu, "OUT", tmp_path)
    first = '<select name="selSthana"><option trans="x" value="1">x</option></select>'
    pages = iter([first, "<html></html>", "bad \ud800 text"])   # the chapter text cannot be written
    monkeypatch.setattr(enighantu, "_post", lambda path, form: next(pages))
    with pytest.raises(UnicodeEncodeError):
        enighantu.fetch("MN", pause=0)
    assert not list(tmp_path.iterdir())      # nothing left that the next run would skip as "already saved"
