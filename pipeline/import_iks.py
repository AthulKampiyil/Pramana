"""Copy the Guḍūcī facts proposed in the IKS project (Medhya Rasāyana knowledge base) into Pramāṇa.

    python pipeline/import_iks.py /path/to/Ayurveda          # writes data/proposed/iks_*.csv

What is copied: Guḍūcī rows of the IKS agent's proposed tabs (properties, indications, prescriptions) and the
source names they need. Columns are the sheet's (TABS in build_kb.py) plus `status` / `entered_by`; the review
status is kept as it is (draft / uncertain): nothing is marked reviewed.

What is NOT copied (decision of 10 Dec 2026):
- verse text (`verse_dev`): mostly from e-Nighantu ("Copyright CCRAS, All Rights Reserved: research use, cite,
  don't republish") and this repository is public. The source and verse number are kept, so the verse can be
  looked up; on the laptop the app shows the verse from the locally downloaded e-Nighantu when it is indexed.
- rows from VARI's private compilation (source VARI-C, a reference to the compilation, or a source the IKS project
  knows only through it, such as Rājavallabha): VARI's permission covers their validated data with credit; none
  of these rows has been validated yet.
- rows whose status is rejected, or without a source or verse number.

The app loads these files next to the sheet (pramana/graph.py, PRAMANA_IKS_DATA=1, the default). Credit:
"IKS BG Samvardhan Yojana project, Medhya Rasāyana knowledge base (IIIT Kottayam with VARI), draft data".
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from build_kb import TABS  # noqa: E402

OUT = ROOT / "data" / "proposed"
HERB = "guduci"
FILES = {
    "properties": ["P1-C1-04_guduci_properties.csv"],
    "indications": ["P1-C1-05_guduci_indications.csv"],
    "prescriptions": ["P1-C1-05_guduci_prescriptions.csv", "P1-C1-05b_gretil_prescriptions.csv"],
}
KEEP = ["status", "entered_by"]
DROP_TEXT = ["verse_dev", "translation"]
PRIVATE = ("vari-c", "vari compilation", "vari comp")


def _private(row: pd.Series, private_sources: set[str]) -> bool:
    if row.get("source_id", "") in private_sources:
        return True
    hay = " ".join(str(row.get(c, "")) for c in ("source_id", "verse_ref", "item_note", "special_note", "check_note"))
    return any(p in hay.lower() for p in PRIVATE)


def _all_sources(iks: Path) -> pd.DataFrame:
    frames = [pd.read_csv(p, dtype=str).fillna("") for p in sorted((iks / "data" / "proposed").glob("*sources*.csv"))]
    return pd.concat(frames, ignore_index=True).drop_duplicates("source_id")


def private_sources(iks: Path) -> set[str]:
    """Sources the IKS project knows only through VARI's compilation (e.g. Rājavallabha, quoted there)."""
    df = _all_sources(iks)
    hay = (df["source_id"] + " " + df["edition_or_link"] + " " + df.get("note", "")).str.lower()
    return set(df.loc[hay.apply(lambda h: any(p in h for p in PRIVATE)), "source_id"])


def load(iks: Path, tab: str) -> tuple[pd.DataFrame, dict]:
    frames = [pd.read_csv(iks / "data" / "proposed" / f, dtype=str).fillna("") for f in FILES[tab]]
    df = pd.concat(frames, ignore_index=True)
    n = len(df)
    df = df[df["dravya_id"] == HERB]
    skipped = {"other herb": n - len(df)}
    priv = private_sources(iks)
    mask = df.apply(lambda r: _private(r, priv), axis=1)
    skipped["VARI compilation"] = int(mask.sum())
    df = df[~mask]
    bad = (df["source_id"] == "") | (df["verse_ref"] == "") | (df.get("status", "") == "rejected")
    skipped["no source / ref, or rejected"] = int(bad.sum())
    df = df[~bad].copy()
    for c in DROP_TEXT:
        if c in df:
            df[c] = ""
    cols = TABS[tab] + [c for c in KEEP if c in df]
    return df[cols], skipped


def sources(iks: Path, used: set[str]) -> pd.DataFrame:
    sheet = pd.read_excel(ROOT / "data" / "medhya_kb.xlsx", sheet_name="sources", dtype=str).fillna("")
    known = set(sheet["source_id"])
    allsrc = _all_sources(iks)
    need = allsrc[allsrc["source_id"].isin(used - known)]
    missing = used - known - set(need["source_id"])
    if missing:
        raise SystemExit(f"source ids without a name in the IKS data: {sorted(missing)}")
    return need[TABS["sources"]]


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("iks_repo", type=Path, help="folder of the IKS project (the Ayurveda repository)")
    a = ap.parse_args(argv)
    used: set[str] = set()
    for tab in FILES:
        df, skipped = load(a.iks_repo, tab)
        used |= set(df["source_id"])
        df.to_csv(OUT / f"iks_guduci_{tab}.csv", index=False)
        print(f"{tab}: {len(df)} rows written; skipped {skipped}")
    src = sources(a.iks_repo, used)
    src.to_csv(OUT / "iks_sources.csv", index=False)
    print(f"sources: {len(src)} new names ({', '.join(src['source_id'])})")


if __name__ == "__main__":
    main()
