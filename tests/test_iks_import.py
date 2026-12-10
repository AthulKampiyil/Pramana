"""IKS Guḍūcī facts loaded next to the sheet (pipeline/import_iks.py, pramana/graph.py)."""
import pandas as pd
import pytest

from pramana.config import PROPOSED
from pramana.graph import SheetKB

FILES = [PROPOSED / f"iks_guduci_{t}.csv" for t in ("properties", "indications", "prescriptions")]
pytestmark = pytest.mark.skipif(not all(f.exists() for f in FILES), reason="IKS import not present")


def test_imported_rows_carry_no_verse_text_and_no_vari_compilation():
    for f in FILES:
        df = pd.read_csv(f, dtype=str).fillna("")
        assert (df["verse_dev"] == "").all() and (df.get("translation", pd.Series([""])) == "").all()
        hay = df.astype(str).agg(" ".join, axis=1).str.lower()
        assert not hay.str.contains("vari-c|vari compilation|vari comp").any()
        assert set(df["status"]) <= {"draft", "uncertain", "draft_llm"}
        assert (df["source_id"] != "").all() and (df["verse_ref"] != "").all()


def test_rows_are_added_next_to_the_sheet_without_repeating_its_facts(monkeypatch):
    monkeypatch.setenv("PRAMANA_IKS_DATA", "1")
    kb = SheetKB()
    props = kb.rows("properties", "guduci")
    iks = [r for r in props if r.get("origin") == "iks"]
    sheet = [r for r in props if r.get("origin") != "iks"]
    assert iks and sheet
    seen = {(r["property_type"], r["value"], r["source_id"]) for r in sheet}
    assert not any((r["property_type"], r["value"], r["source_id"]) in seen for r in iks)
    names = kb.sources()
    assert all(r["source_id"] in names for r in iks)


def test_switch_off(monkeypatch):
    monkeypatch.setenv("PRAMANA_IKS_DATA", "0")
    assert not any(r.get("origin") == "iks" for r in SheetKB().rows("properties", "guduci"))
