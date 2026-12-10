"""Neo4j path without a database: the loader's schema, the reader's row mapping, parity with the sheet,
and that the chosen facts backend is never silent.

A fake driver returns records shaped exactly as Neo4jKB.QUERY returns them for data loaded by
pipeline/build_kb.py, built here from the same sheet rows. If the loader or the reader drift apart, the
parity test fails: on 3 Dec 2026 every graph fact was silently dropped because :Verse had no source_id.
"""
import inspect

import pytest

from pipeline import build_kb
from pramana import graph
from pramana.graph import ID_COL, Neo4jKB, SheetKB

HERB = "guduci"


def _records(sheet: SheetKB, herb: str) -> list[dict]:
    """What Neo4jKB.QUERY returns after build_kb.load() has loaded `sheet` (one record per claim)."""
    label = {"synonyms": "SynonymClaim", "prescriptions": "Prescription", "properties": "PropertyClaim",
             "indications": "IndicationClaim"}
    out = []
    for tab in label:
        for r in sheet.rows(tab, herb, include_rejected=True):
            has_verse = bool(build_kb.verse_key(r))
            c = {"id": r[ID_COL[tab]], **build_kb.workflow_props(r)}
            if tab == "properties":
                c.update(property_type=r["property_type"], value=r["value"], item_note=r.get("item_note", ""))
            if tab == "indications":
                c.update(faculty=r.get("faculty_affected", ""), legacy_note=r.get("legacy_note", ""))
            parts = [r["plant_part"]] if r.get("plant_part") else build_kb.split_list(r.get("plant_parts", ""))
            out.append({
                "labels": ["KB", "Claim", label[tab]], "c": c,
                "source_id": r["source_id"] if has_verse else (c["source_id"] or None),
                "verse_ref": r["verse_ref"] if has_verse else (c["verse_ref"] or None),
                "verse_dev": r.get("verse_dev") or None, "translation": r.get("translation") or None,
                "property_type": r.get("property_type") or None, "value": r.get("value") or None,
                "synonym_iast": r.get("synonym_iast") or None, "synonym_dev": r.get("synonym_dev") or None,
                "parts": parts, "kalpana": r.get("kalpana") or r.get("context_kalpana") or None,
                "anupana": r.get("anupana") or None, "condition": r.get("condition") or None,
                "effects": build_kb.split_list(r.get("indications", "")), "formulation": r.get("formulation") or None,
            })
    return out


class FakeDriver:
    def __init__(self, records, cautions=()):
        self.records, self.caution_records, self.closed = records, list(cautions), False

    def execute_query(self, query, d=None, database_=None, **_):
        return (self.caution_records if "HAS_CAUTION" in query else self.records), None, None

    def close(self):
        self.closed = True


@pytest.fixture(scope="module")
def sheet():
    return SheetKB(iks=False)   # the graph is loaded from the sheet alone


@pytest.fixture(scope="module")
def neo(sheet):
    from pramana.config import get_settings
    return Neo4jKB(get_settings(), driver=FakeDriver(_records(sheet, HERB)), iks=False)


def test_loader_writes_what_the_reader_needs():
    src = inspect.getsource(build_kb.load)
    assert "v.source_id = r.source_id" in src, "Verse nodes must carry source_id (Neo4jKB reads it)"
    assert build_kb.workflow_props({c: "" for c in build_kb.WORKFLOW} | {"source_id": "CS", "verse_ref": "1"}) \
        == {**{c: "" for c in build_kb.WORKFLOW}, "source_id": "CS", "verse_ref": "1"}


@pytest.mark.parametrize("tab", ["properties", "prescriptions", "indications", "synonyms"])
def test_rows_match_the_sheet(sheet, neo, tab):
    keys = ["source_id", "verse_ref", "status", ID_COL[tab]] + {
        "properties": ["property_type", "value"], "synonyms": ["synonym_iast"],
        "indications": ["condition"], "prescriptions": ["kalpana", "anupana", "indications"]}[tab]
    want = sorted(tuple(r.get(k, "") for k in keys) for r in sheet.rows(tab, HERB))
    got = sorted(tuple(r.get(k, "") for k in keys) for r in neo.rows(tab, HERB))
    assert got == want and want, f"{tab}: graph rows differ from the sheet"


def test_graph_facts_reach_the_evidence(monkeypatch, sheet, neo):
    """The bug of 3 Dec: graph rows had no source, so retrieve dropped them all. Same evidence either way now."""
    from pramana import retrieve
    from pramana.synonyms import parse
    q = parse("Which form of Guḍūcī is used for memory?")
    monkeypatch.setattr(retrieve, "get_kb", lambda: sheet)
    from_sheet = [(e.source_id, e.ref, sorted(e.facts)) for e in retrieve._fact_groups(q)]
    monkeypatch.setattr(retrieve, "get_kb", lambda: neo)
    from_graph = [(e.source_id, e.ref, sorted(e.facts)) for e in retrieve._fact_groups(q)]
    assert from_sheet and sorted(from_graph) == sorted(from_sheet)


def test_cautions_from_graph_else_sheet(sheet):
    from pramana.config import get_settings
    empty = Neo4jKB(get_settings(), driver=FakeDriver([]))
    assert empty.cautions(HERB) == sheet.cautions(HERB)            # nothing in the graph -> CSV / sheet tab
    rec = {"c": {"id": "CA-9", "caution": "test caution", "population": "pregnancy", "status": "draft",
                 "source_id": "", "verse_ref": ""}, "source_id": None, "verse_ref": None}
    full = Neo4jKB(get_settings(), driver=FakeDriver([], cautions=[rec]))
    got = full.cautions(HERB)
    assert [r["caution_id"] for r in got] == ["CA-9"] and got[0]["caution"] == "test caution"


@pytest.fixture
def fresh_kb(monkeypatch):
    from pramana import config
    for k in ("NEO4J_URI", "NEO4J_PASSWORD", "NEO4J_USER", "NEO4J_USERNAME", "NEO4J_DATABASE", "PRAMANA_KB"):
        monkeypatch.delenv(k, raising=False)
    # Ignore the developer's real .env, which may configure a live database.
    monkeypatch.setattr(config, "_load_dotenv", lambda *a, **k: None)
    graph.get_kb.cache_clear()
    yield monkeypatch
    graph.get_kb.cache_clear()


def test_backend_sheet_when_not_configured(fresh_kb):
    assert graph.kb_status() == {"backend": "sheet", "reason": "Neo4j not configured"}


def test_auto_falls_back_with_a_reason(fresh_kb):
    fresh_kb.setenv("NEO4J_URI", "bolt://127.0.0.1:1")
    fresh_kb.setenv("NEO4J_PASSWORD", "x")
    st = graph.kb_status()
    assert st["backend"] == "sheet" and st["reason"].startswith("Neo4j unreachable")


def test_strict_neo4j_fails_loudly(fresh_kb):
    fresh_kb.setenv("PRAMANA_KB", "neo4j")
    with pytest.raises(RuntimeError, match="not set"):
        graph.get_kb()
    graph.get_kb.cache_clear()
    fresh_kb.setenv("NEO4J_URI", "bolt://127.0.0.1:1")
    fresh_kb.setenv("NEO4J_PASSWORD", "x")
    with pytest.raises(RuntimeError, match="unreachable"):
        graph.get_kb()


def test_username_alias(fresh_kb):
    from pramana.config import get_settings
    fresh_kb.setenv("NEO4J_USERNAME", "aura-user")
    assert get_settings().neo4j_user == "aura-user"


def test_answer_and_api_report_the_facts_backend(fresh_kb):
    from fastapi.testclient import TestClient

    from pramana.api import app
    from pramana.pipeline import answer
    assert answer("Which form of Guḍūcī is used for memory?").facts_backend == "sheet"
    c = TestClient(app)
    assert c.get("/api/meta").json()["facts"] == "sheet"
    assert c.get("/api/health").json()["facts_reason"] == "Neo4j not configured"
