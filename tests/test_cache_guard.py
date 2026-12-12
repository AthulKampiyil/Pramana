"""The committed demo cache must never hold e-Nighantu text (CCRAS, all rights reserved). 12 Dec 2026."""
import pytest

from pramana.cache import save
from pramana.schema import Answer, Evidence


def test_cache_refuses_e_nighantu_evidence(tmp_path):
    a = Answer(question="q")
    a.evidence = [Evidence(eid="E1", kind="verse", source_id="KN", source_name="x", ref="1",
                           note="from the enighantu text index")]
    with pytest.raises(ValueError, match="e-Nighantu"):
        save([a], {}, tmp_path / "c.json")
    assert not (tmp_path / "c.json").exists()


def test_cache_saves_other_evidence(tmp_path):
    a = Answer(question="q")
    a.evidence = [Evidence(eid="E1", kind="verse", source_id="CS", source_name="x", ref="1",
                           note="from the sarit text index")]
    save([a], {}, tmp_path / "c.json")
    assert (tmp_path / "c.json").exists()
