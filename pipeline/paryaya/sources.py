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
import os
import shutil
import sys
import time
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


# the texts the verse index is built from (the dictionaries and term lists are used only by the synonym finder)
INDEX_TEXTS = [n for n in FILES if n.endswith((".txt", ".xml")) and n != "mw.txt"]


def _download(url: str, p: Path, tries: int = 3) -> None:
    """Stream to `<name>.part`, then rename: a broken download never leaves a half file that looks complete."""
    part = p.with_name(p.name + ".part")
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "medhya-kb-research-script"})
            with urllib.request.urlopen(req, timeout=300) as r, open(part, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            if part.stat().st_size == 0:
                raise OSError("empty download")
            os.replace(part, p)
            return
        except Exception:  # noqa: BLE001 - retried, then reported by ensure()
            part.unlink(missing_ok=True)
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


def ensure(force: bool = False, names: list[str] | None = None) -> list[str]:
    """Download the missing files (all, or only `names`). One unreachable site does not stop the others: the
    failures are printed and returned, and the caller decides whether they matter."""
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    failed = []
    for name in names or list(FILES):
        url, _, desc = FILES[name]
        p = path(name)
        if p.exists() and p.stat().st_size > 0 and not force:
            continue
        print(f"downloading {desc} …", flush=True)
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            _download(url, p)
            print(f"  -> {p} ({p.stat().st_size // 1024} KB)", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  !! {name} not downloaded: {e}", flush=True)
            failed.append(name)
    if failed:
        print(f"{len(failed)} file(s) missing: {', '.join(failed)} (run again later)", flush=True)
    return failed


if __name__ == "__main__":
    missing = ensure(force="--force" in sys.argv)
    if missing:
        sys.exit(1)
    print("all sources present in", SRC_DIR)
