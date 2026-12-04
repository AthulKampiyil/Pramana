"""Live Neo4j check, run only against a real database:

    NEO4J_TEST_URI=neo4j+s://<id>.databases.neo4j.io NEO4J_TEST_PASSWORD=... python -m pytest tests/test_neo4j_live.py

It (re)loads the sheet with pipeline/build_kb.py (which deletes and rewrites ONLY :KB nodes), then checks that the
graph returns the same Guḍūcī facts as the sheet and that an answer's evidence comes from the graph.
"""
import os

import pytest

URI = os.environ.get("NEO4J_TEST_URI")
pytestmark = pytest.mark.skipif(not URI, reason="set NEO4J_TEST_URI (and NEO4J_TEST_PASSWORD) to run")


@pytest.fixture(scope="module")
def loaded():
    mp = pytest.MonkeyPatch()
    mp.setenv("NEO4J_URI", URI)
    mp.setenv("NEO4J_PASSWORD", os.environ.get("NEO4J_TEST_PASSWORD", ""))
    mp.setenv("NEO4J_USER", os.environ.get("NEO4J_TEST_USER", "neo4j"))
    mp.setenv("NEO4J_DATABASE", os.environ.get("NEO4J_TEST_DATABASE", "neo4j"))
    mp.setenv("PRAMANA_KB", "neo4j")
    from pipeline import build_kb
    data = build_kb.load_sheet(build_kb.DEFAULT_SHEET)
    errors, _, vocab = build_kb.validate(data)
    assert not errors
    build_kb.load(data, vocab, include_rejected=False)
    from pramana import graph
    graph.get_kb.cache_clear()
    yield graph.get_kb()
    graph.get_kb.cache_clear()
    mp.undo()


@pytest.mark.parametrize("tab", ["properties", "prescriptions", "indications", "synonyms"])
def test_graph_matches_sheet(loaded, tab):
    from pramana.graph import ID_COL, SheetKB
    keys = ["source_id", "verse_ref", "status", ID_COL[tab]]
    want = sorted(tuple(r.get(k, "") for k in keys) for r in SheetKB().rows(tab, "guduci"))
    got = sorted(tuple(r.get(k, "") for k in keys) for r in loaded.rows(tab, "guduci"))
    assert got == want


def test_answer_uses_graph_facts(loaded):
    from pramana.pipeline import answer
    a = answer("Which form of Guḍūcī is used for memory?")
    assert a.facts_backend == "neo4j"
    assert any(e.kind == "fact" for e in a.evidence), "no knowledge-graph facts reached the evidence"
