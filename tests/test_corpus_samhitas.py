"""The SARIT Saṃhitā parser finds the key Medhya Rasāyana verses under the references the sheet uses.
Skipped when the texts are not downloaded (run: python -m pipeline.paryaya.sources)."""
import pytest

from pipeline.paryaya.corpus import load_samhitas, sarit_ref
from pipeline.paryaya.sources import path

NEEDED = ["caraka_sarit.xml", "susruta_sarit.xml", "astangahrdaya_sarit.xml"]
pytestmark = pytest.mark.skipif(not all(path(f).exists() for f in NEEDED), reason="SARIT texts not downloaded")


@pytest.fixture(scope="module")
def corpus():
    return {src: {v.ref: v.text for v in vs} for src, vs in load_samhitas().items()}


def test_ref_conversion():
    assert sarit_ref("Ca.6.1.3.30") == "Ci 1.3.30"
    assert sarit_ref("Ah.6.39.044a") == "Ut 39.44"
    assert sarit_ref("Su.1.4.9ab") == "Sū 4.9"
    assert sarit_ref("not-an-id") is None


def test_caraka_medhya_rasayana(corpus):
    assert "maṇḍūkaparṇyāḥ svarasaḥ" in corpus["CS"]["Ci 1.3.30"]
    assert "medhyā viśeṣeṇa" in corpus["CS"]["Ci 1.3.31"]


def test_caraka_vayahsthapana_group_lists_amrta(corpus):
    assert "vayaḥsthāpanāni" in corpus["CS"]["Sū 4.18"]
    assert "amṛtā" in corpus["CS"]["Sū 4.18"]


def test_astangahrdaya_medhya_rasayana(corpus):
    assert "maṇḍūkaparṇyāḥ" in corpus["AH"]["Ut 39.44"]
    assert "medhyā viśeṣeṇa" in corpus["AH"]["Ut 39.45"]


def test_susruta_has_all_sthanas(corpus):
    assert {r.split()[0] for r in corpus["SS"]} == {"Sū", "Ni", "Śā", "Ci", "Ka", "Ut"}
    assert any(r.startswith("Ci 28.") for r in corpus["SS"])
