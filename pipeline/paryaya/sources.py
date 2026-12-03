"""Download the open-licence source texts used by the synonym finder.

    python -m pipeline.paryaya.sources

Files go to data/sources/ (not committed to git; re-download any time).

Licences / attribution (cite these in reports):
  * GRETIL e-texts (Göttingen Register of Electronic Texts in Indian Languages), CC BY-NC-SA 4.0
      - Rājanighaṇṭu of Narahari, ed. Calcutta 1933, input by Oliver Hellwig
      - Aṣṭāṅganighaṇṭu of Vāhaṭa, ed. P.V. Sharma 1973, input by Oliver Hellwig
      - Amarakośa (Nāmaliṅgānuśāsana), input by Avinash Sathaye
      - Bhāvaprakāśa (three chapters, incl. part of the Nighaṇṭu), ed. 1947, input by Oliver Hellwig
      - Carakasaṃhitā (parts) with Āyurvedadīpikā, ed. Trikamji 1994, input by Oliver Hellwig
  * Monier-Williams Sanskrit-English Dictionary, Cologne Digital Sanskrit Dictionaries, CC BY-SA 4.0
  * SARIT (Search and Retrieval of Indic Texts) TEI editions, CC BY-SA 3.0 (https://sarit.indology.info)
      - Carakasaṃhitā (complete root text)
      - Suśrutasaṃhitā (complete root text)
      - Aṣṭāṅgahṛdayasaṃhitā of Vāgbhaṭa (all six sthānas)
      - Āyurvedadīpikā of Cakrapāṇidatta (commentary on Caraka)
  * WHO international standard terminologies on Ayurveda (2022), CC BY-NC-SA 3.0 IGO
  * NAMASTE portal (Ministry of Ayush): Standardised Ayurveda Terminology (SAT), terms of use not stated
"""
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT / "data" / "sources"
GRETIL = "https://gretil.sub.uni-goettingen.de/gretil/corpustei/transformations/plaintext/"
SARIT = "https://raw.githubusercontent.com/sarit/SARIT-corpus/master/"

FILES = {
    # local name: (url, our source_id, description)
    "rajanighantu.txt": (GRETIL + "sa_narahari-rAjanighaNTu.txt", "RN", "Rājanighaṇṭu"),
    "astanganighantu.txt": (GRETIL + "sa_vAhaTa-aSTAGganighaNTu.txt", "AN", "Aṣṭāṅganighaṇṭu"),
    "amarakosa.txt": (GRETIL + "sa_amarasiMha-nAmaliGgAnuzAsana.txt", "AK", "Amarakośa"),
    "bhavaprakasa.txt": (GRETIL + "sa_bhAvamizra-bhAvaprakAza.txt", "BPN", "Bhāvaprakāśa (partial)"),
    "caraka.txt": (GRETIL + "sa_agniveza-carakasaMhitA-parts-comm.txt", "CS", "Carakasaṃhitā (parts)"),
    "caraka_sarit.xml": (SARIT + "carakasamhita.xml", "CS", "Carakasaṃhitā (SARIT, complete)"),
    "susruta_sarit.xml": (SARIT + "susrutasamhita.xml", "SS", "Suśrutasaṃhitā (SARIT)"),
    "astangahrdaya_sarit.xml": (SARIT + "astangahrdayasamhita.xml", "AH", "Aṣṭāṅgahṛdaya (SARIT)"),
    "cakrapani_sarit.xml": (SARIT + "cakrapanidatta-ayurvedadipika.xml", "CS-AD",
                            "Āyurvedadīpikā of Cakrapāṇidatta on Caraka (SARIT)"),
    "who/who_ist_ayurveda.pdf": ("https://iris.who.int/server/api/core/bitstreams/bd4c0a7d-f7b2-420e-8c93-0ecb9009f718/content",
                                 "WHO-IST", "WHO international standard terminologies on Ayurveda"),
    "namaste/ayu_sat_table_combined.xlsx": ("https://namaste.ayush.gov.in/admin/assets/excel/namaste/ayu_sat_table_combined.xlsx",
                                            "NAMASTE-SAT", "NAMASTE Standardised Ayurveda Terminology (Excel)"),
    "mw.txt": ("https://raw.githubusercontent.com/sanskrit-lexicon/csl-orig/master/v02/mw/mw.txt",
               "MW", "Monier-Williams dictionary (Cologne)"),
}


def path(name: str) -> Path:
    return SRC_DIR / name


def ensure(force: bool = False) -> None:
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    for name, (url, _, desc) in FILES.items():
        p = path(name)
        if p.exists() and p.stat().st_size > 0 and not force:
            continue
        print(f"downloading {desc} …", flush=True)
        p.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "medhya-kb-research-script"})
        with urllib.request.urlopen(req, timeout=300) as r, open(p, "wb") as f:
            f.write(r.read())
        print(f"  -> {p} ({p.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    ensure(force="--force" in sys.argv)
    print("all sources present in", SRC_DIR)
