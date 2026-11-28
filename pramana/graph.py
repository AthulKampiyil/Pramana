"""Facts about a herb, from the knowledge graph (Neo4j AuraDB) or, when no database is configured, straight
from the data sheet `data/medhya_kb.xlsx`. Both return rows with the sheet's column names (TABS in
pipeline/build_kb.py), so the rest of the pipeline does not care where the facts came from.

Cautions come from a `cautions` tab when the sheet has one; until then from `data/proposed/*cautions*.csv`
(agent drafts, shown with their `draft` status).
"""
from __future__ import annotations

from functools import lru_cache

import pandas as pd

from .config import PROPOSED, SHEET, SYNONYM_CANDIDATES, Settings, get_settings

CLAIM_TABS = ("synonyms", "prescriptions", "properties", "indications")
STATUS_RANK = {"accepted": 0, "edited": 1, "self_checked": 2, "draft": 3, "uncertain": 4, "legacy_unsourced": 5,
               "rejected": 9}


def weakest(statuses) -> str:
    s = [x for x in statuses if x]
    return max(s, key=lambda x: STATUS_RANK.get(x, 6)) if s else ""


class SheetKB:
    name = "sheet"

    def __init__(self, sheet=SHEET):
        xl = pd.read_excel(sheet, sheet_name=None, dtype=str)
        self.tabs = {k: v.fillna("").apply(lambda c: c.str.strip()) if len(v) else v.fillna("")
                     for k, v in xl.items()}
        self._cautions = self._load_cautions()

    def _load_cautions(self) -> pd.DataFrame:
        if "cautions" in self.tabs:
            return self.tabs["cautions"]
        frames = [pd.read_csv(p, dtype=str).fillna("") for p in sorted(PROPOSED.glob("*cautions*.csv"))]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    # -- tables
    def dravyas(self) -> list[dict]:
        return self.tabs["dravyas"].to_dict("records")

    def sources(self) -> dict[str, str]:
        df = self.tabs["sources"]
        return dict(zip(df["source_id"], df["name"]))

    def rows(self, tab: str, dravya_id: str, include_rejected: bool = False) -> list[dict]:
        df = self.tabs.get(tab)
        if df is None or not len(df):
            return []
        df = df[df["dravya_id"] == dravya_id]
        if not include_rejected and "status" in df:
            df = df[df["status"] != "rejected"]
        return [{**r, "_tab": tab} for r in df.to_dict("records")]

    def cautions(self, dravya_id: str) -> list[dict]:
        df = self._cautions
        if not len(df):
            return []
        df = df[(df["dravya_id"] == dravya_id) & (df.get("status", "") != "rejected")]
        return df.to_dict("records")

    def synonym_candidates(self, dravya_id: str) -> list[dict]:
        """Paryāya Finder output (not yet pasted into the sheet): used only to recognise names in questions."""
        try:
            df = pd.read_excel(SYNONYM_CANDIDATES, sheet_name="paste_into_synonyms_tab", dtype=str).fillna("")
        except (FileNotFoundError, ValueError):
            return []
        return df[df["dravya_id"] == dravya_id].to_dict("records")


class Neo4jKB(SheetKB):
    """Claims from AuraDB (loaded by pipeline/build_kb.py). Names, sources, synonym candidates and cautions
    still come from the sheet/CSV, which are small and always present."""
    name = "neo4j"

    QUERY = """
    MATCH (c:Claim)-[:OF_DRAVYA]->(d:Dravya {id: $d})
    OPTIONAL MATCH (c)-[:STATED_IN]->(v:Verse)
    OPTIONAL MATCH (c)-[:CLAIMS_VALUE]->(val)
    OPTIONAL MATCH (c)-[:OF_PART|USES_PART]->(pp:PlantPart)
    OPTIONAL MATCH (c)-[:IN_KALPANA|HAS_KALPANA]->(k:Kalpana)
    OPTIONAL MATCH (c)-[:HAS_ANUPANA]->(a:Anupana)
    OPTIONAL MATCH (c)-[:TREATS]->(cond:Condition)
    OPTIONAL MATCH (c)-[:HAS_INDICATION]->(kv)
    OPTIONAL MATCH (c)-[:IN_FORMULATION]->(f:Formulation)
    RETURN labels(c) AS labels, properties(c) AS c, v.source_id AS source_id, v.ref AS verse_ref,
           v.text_dev AS verse_dev, v.translation AS translation, val.type AS property_type, val.value AS value,
           collect(DISTINCT pp.name) AS parts, k.name AS kalpana, a.name AS anupana, cond.name AS condition,
           collect(DISTINCT kv.value) AS effects, f.name AS formulation
    """
    TAB_OF = {"SynonymClaim": "synonyms", "Prescription": "prescriptions", "PropertyClaim": "properties",
              "IndicationClaim": "indications"}

    def __init__(self, s: Settings, sheet=SHEET):
        super().__init__(sheet)
        from neo4j import GraphDatabase
        self.db = s.neo4j_database
        self.driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
        self.driver.verify_connectivity()
        self._claims: dict[str, list[dict]] = {}

    def _all(self, dravya_id: str) -> list[dict]:
        if dravya_id not in self._claims:
            recs, _, _ = self.driver.execute_query(self.QUERY, d=dravya_id, database_=self.db)
            out = []
            for r in recs:
                tab = next((self.TAB_OF[l] for l in r["labels"] if l in self.TAB_OF), None)
                if not tab:
                    continue
                c = dict(r["c"])
                row = {**c, "_tab": tab, "dravya_id": dravya_id, "source_id": r["source_id"] or "",
                       "verse_ref": r["verse_ref"] or "", "verse_dev": r["verse_dev"] or "",
                       "translation": r["translation"] or "", "property_type": r["property_type"] or "",
                       "value": r["value"] or "", "plant_part": ", ".join(r["parts"]),
                       "plant_parts": ", ".join(r["parts"]), "kalpana": r["kalpana"] or "",
                       "context_kalpana": r["kalpana"] or "", "anupana": r["anupana"] or "",
                       "condition": r["condition"] or "", "indications": ", ".join(r["effects"]),
                       "formulation": r["formulation"] or "", "faculty_affected": c.get("faculty", "")}
                out.append({k: ("" if v is None else v) for k, v in row.items()})
            self._claims[dravya_id] = out
        return self._claims[dravya_id]

    def rows(self, tab: str, dravya_id: str, include_rejected: bool = False) -> list[dict]:
        return [r for r in self._all(dravya_id)
                if r["_tab"] == tab and (include_rejected or r.get("status") != "rejected")]


@lru_cache(maxsize=1)
def get_kb() -> SheetKB:
    s = get_settings()
    if s.use_graph:
        try:
            return Neo4jKB(s)
        except Exception as e:  # noqa: BLE001 - fall back so the app still answers
            print(f"[pramana] Neo4j unavailable ({e}); using the data sheet instead", flush=True)
    return SheetKB()
