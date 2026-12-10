"""Facts about a herb, from the knowledge graph (Neo4j AuraDB) or, when no database is configured, straight
from the data sheet `data/medhya_kb.xlsx`. Both return rows with the sheet's column names (TABS in
pipeline/build_kb.py), so the rest of the pipeline does not care where the facts came from.

Cautions come from a `cautions` tab when the sheet has one; until then from `data/proposed/*cautions*.csv`
(agent drafts, shown with their `draft` status).
"""
from __future__ import annotations

import logging
import threading
import os
import time
from functools import lru_cache

import pandas as pd

from .textutil import nfc
from .config import PROPOSED, SHEET, SYNONYM_CANDIDATES, Settings, get_settings

CLAIM_TABS = ("synonyms", "prescriptions", "properties", "indications")
log = logging.getLogger("pramana.graph")
STATUS_RANK = {"accepted": 0, "edited": 1, "self_checked": 2, "draft": 3, "uncertain": 4, "legacy_unsourced": 5,
               "rejected": 9}


def weakest(statuses) -> str:
    s = [x for x in statuses if x]
    return max(s, key=lambda x: STATUS_RANK.get(x, 6)) if s else ""


class SheetKB:
    name = "sheet"

    def __init__(self, sheet=SHEET, iks: bool | None = None):
        self._use_iks = iks
        xl = pd.read_excel(sheet, sheet_name=None, dtype=str)
        self.tabs = {k: v.fillna("").apply(lambda c: c.str.strip()) if len(v) else v.fillna("")
                     for k, v in xl.items()}
        self._cautions = self._load_cautions()
        self._iks = self._load_iks()
        if "iks_sources" in self._iks and "sources" in self.tabs:
            self.tabs["sources"] = pd.concat([self.tabs["sources"], self._iks.pop("iks_sources")], ignore_index=True)

    # same fact from the same book: the sheet row is kept (it may carry VARI's verse text and translation)
    IKS_KEY = {"properties": ["property_type", "value", "source_id"], "indications": ["condition", "source_id"],
               "prescriptions": ["formulation", "source_id"]}

    def _load_iks(self) -> dict[str, pd.DataFrame]:
        """Guḍūcī facts proposed in the IKS project (pipeline/import_iks.py): draft rows, no verse text. Loaded next
        to the sheet unless PRAMANA_IKS_DATA=0."""
        use = self._use_iks
        if use is None:
            use = os.environ.get("PRAMANA_IKS_DATA", "1").strip().lower() not in ("0", "false", "no", "off")
        if not use:
            return {}
        out: dict[str, pd.DataFrame] = {}
        for tab, key in self.IKS_KEY.items():
            f = PROPOSED / f"iks_guduci_{tab}.csv"
            if not f.exists():
                continue
            df = pd.read_csv(f, dtype=str).fillna("").apply(lambda c: c.str.strip())
            sheet = self.tabs.get(tab)
            if sheet is not None and len(sheet) and all(k in sheet for k in key + ["dravya_id"]):
                have = set(map(tuple, sheet[["dravya_id"] + key].map(nfc).values.tolist()))
                df = df[[tuple(nfc(x) for x in t) not in have for t in df[["dravya_id"] + key].values.tolist()]]
            out[tab] = df
        f = PROPOSED / "iks_sources.csv"
        if out and f.exists():
            src = pd.read_csv(f, dtype=str).fillna("")
            known = set(self.tabs.get("sources", pd.DataFrame(columns=["source_id"]))["source_id"])
            out["iks_sources"] = src[~src["source_id"].isin(known)]
        return out

    def _iks_rows(self, tab: str, dravya_id: str, include_rejected: bool = False) -> list[dict]:
        df = self._iks.get(tab)
        if df is None or not len(df):
            return []
        df = df[df["dravya_id"] == dravya_id]
        if not include_rejected:
            df = df[df.get("status", "") != "rejected"]
        return [{**r, "_tab": tab, "origin": "iks"} for r in df.to_dict("records")]

    def _load_cautions(self) -> pd.DataFrame:
        if "cautions" in self.tabs:
            return self.tabs["cautions"]
        frames = [pd.read_csv(p, dtype=str).fillna("") for p in sorted(PROPOSED.glob("*cautions*.csv"))]
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    # -- tables
    def dravyas(self) -> list[dict]:
        return self.tabs["dravyas"].to_dict("records")

    def sources(self) -> dict[str, str]:
        from .enighantu import SOURCE_NAMES   # names of e-Nighantu books that are not in the sheet's tab
        df = self.tabs["sources"]
        return {**SOURCE_NAMES, **dict(zip(df["source_id"], df["name"]))}

    def rows(self, tab: str, dravya_id: str, include_rejected: bool = False) -> list[dict]:
        df = self.tabs.get(tab)
        if df is None or not len(df):
            return []
        df = df[df["dravya_id"] == dravya_id]
        if not include_rejected and "status" in df:
            df = df[df["status"] != "rejected"]
        return [{**r, "_tab": tab} for r in df.to_dict("records")] + self._iks_rows(tab, dravya_id, include_rejected)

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


ID_COL = {"synonyms": "syn_id", "prescriptions": "rx_id", "properties": "claim_id", "indications": "ind_id"}


class Neo4jKB(SheetKB):
    """Claims and cautions from Neo4j (AuraDB), loaded by pipeline/build_kb.py. Herb names, source names and synonym
    candidates still come from the sheet, which is small and always present."""
    name = "neo4j"

    QUERY = """
    MATCH (c:Claim)-[:OF_DRAVYA]->(d:Dravya {id: $d})
    OPTIONAL MATCH (c)-[:STATED_IN]->(v:Verse)
    OPTIONAL MATCH (v)-[:IN_TEXT]->(t:Text)
    OPTIONAL MATCH (c)-[:NAME]->(n:Name)
    OPTIONAL MATCH (c)-[:CLAIMS_VALUE]->(val)
    OPTIONAL MATCH (c)-[:OF_PART|USES_PART]->(pp:PlantPart)
    OPTIONAL MATCH (c)-[:IN_KALPANA|HAS_KALPANA]->(k:Kalpana)
    OPTIONAL MATCH (c)-[:HAS_ANUPANA]->(a:Anupana)
    OPTIONAL MATCH (c)-[:TREATS]->(cond:Condition)
    OPTIONAL MATCH (c)-[:HAS_INDICATION]->(kv)
    OPTIONAL MATCH (c)-[:IN_FORMULATION]->(f:Formulation)
    RETURN labels(c) AS labels, properties(c) AS c,
           coalesce(v.source_id, t.id, c.source_id) AS source_id, coalesce(v.ref, c.verse_ref) AS verse_ref,
           v.text_dev AS verse_dev, v.translation AS translation, val.type AS property_type, val.value AS value,
           n.iast AS synonym_iast, n.dev AS synonym_dev,
           collect(DISTINCT pp.name) AS parts, k.name AS kalpana, a.name AS anupana, cond.name AS condition,
           collect(DISTINCT kv.value) AS effects, f.name AS formulation
    """
    CAUTIONS = """
    MATCH (d:Dravya {id: $d})-[:HAS_CAUTION]->(c:CautionClaim)
    OPTIONAL MATCH (c)-[:STATED_IN]->(v:Verse)
    RETURN properties(c) AS c, coalesce(v.source_id, c.source_id) AS source_id,
           coalesce(v.ref, c.verse_ref) AS verse_ref
    """
    TAB_OF = {"SynonymClaim": "synonyms", "Prescription": "prescriptions", "PropertyClaim": "properties",
              "IndicationClaim": "indications"}

    def __init__(self, s: Settings, sheet=SHEET, driver=None, iks: bool | None = None):
        super().__init__(sheet, iks)
        self.db = s.neo4j_database
        if driver is None:
            from neo4j import GraphDatabase
            driver = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
            driver.verify_connectivity()
        self.driver = driver
        self._claims: dict[str, list[dict]] = {}
        self._down_until = 0.0

    # After a failed query, answer from the sheet for this long before asking the database again: one answer reads
    # four tabs, and a paused AuraDB would otherwise cost four timeouts per answer (review, 10 Dec 2026).
    RETRY_AFTER = 60.0

    def close(self) -> None:
        self.driver.close()

    @classmethod
    def row_from_record(cls, r, dravya_id: str) -> dict | None:
        """One query record -> a row with the sheet's column names (None for labels this reader does not use)."""
        tab = next((cls.TAB_OF[l] for l in r["labels"] if l in cls.TAB_OF), None)
        if not tab:
            return None
        c = dict(r["c"])
        row = {**c, "_tab": tab, "dravya_id": dravya_id, ID_COL[tab]: c.get("id", ""),
               "source_id": r["source_id"] or "", "verse_ref": r["verse_ref"] or "",
               "verse_dev": r["verse_dev"] or "", "translation": r["translation"] or "",
               "property_type": r["property_type"] or c.get("property_type", ""),
               "value": r["value"] or c.get("value", ""), "synonym_iast": r["synonym_iast"] or "",
               "synonym_dev": r["synonym_dev"] or "", "plant_part": ", ".join(r["parts"]),
               "plant_parts": ", ".join(r["parts"]), "kalpana": r["kalpana"] or "",
               "context_kalpana": r["kalpana"] or "", "anupana": r["anupana"] or "",
               "condition": r["condition"] or "", "indications": ", ".join(r["effects"]),
               "formulation": r["formulation"] or "", "faculty_affected": c.get("faculty", "")}
        return {k: ("" if v is None else v) for k, v in row.items()}

    def _all(self, dravya_id: str) -> list[dict] | None:
        """All claims of a herb from the graph (cached), or None when the graph cannot be reached right now."""
        if dravya_id not in self._claims:
            if time.monotonic() < self._down_until:
                return None
            try:
                recs, _, _ = self.driver.execute_query(self.QUERY, d=dravya_id, database_=self.db)
            except Exception as e:  # noqa: BLE001 - AuraDB paused / network: answer from the sheet this time
                log.warning("Neo4j query failed (%s); using the data sheet for this answer", e)
                KB_STATUS.update(backend="sheet", reason=f"Neo4j query failed: {type(e).__name__}")
                self._down_until = time.monotonic() + self.RETRY_AFTER
                return None
            self._claims[dravya_id] = [row for r in recs if (row := self.row_from_record(r, dravya_id))]
        # the graph answered (now or earlier): say so again after a passing failure
        KB_STATUS.update(backend="neo4j", reason="connected")
        return self._claims[dravya_id]

    def rows(self, tab: str, dravya_id: str, include_rejected: bool = False) -> list[dict]:
        rows = self._all(dravya_id)
        if rows is None:
            return super().rows(tab, dravya_id, include_rejected)
        return ([r for r in rows if r["_tab"] == tab and (include_rejected or r.get("status") != "rejected")]
                + self._iks_rows(tab, dravya_id, include_rejected))

    def cautions(self, dravya_id: str) -> list[dict]:
        """Cautions from the graph; the sheet/CSV ones while the graph has none (no `cautions` tab loaded yet)."""
        if time.monotonic() < self._down_until:
            return super().cautions(dravya_id)
        try:
            recs, _, _ = self.driver.execute_query(self.CAUTIONS, d=dravya_id, database_=self.db)
        except Exception as e:  # noqa: BLE001
            log.warning("Neo4j cautions query failed (%s); using the sheet", e)
            self._down_until = time.monotonic() + self.RETRY_AFTER
            return super().cautions(dravya_id)
        rows = [{**dict(r["c"]), "caution_id": r["c"].get("id", ""), "dravya_id": dravya_id,
                 "source_id": r["source_id"] or "", "verse_ref": r["verse_ref"] or ""} for r in recs]
        rows = [r for r in rows if r.get("status") != "rejected"]
        return rows or super().cautions(dravya_id)


# Which knowledge base answered, and why: shown by the API and the web app ("Facts: Neo4j" / "spreadsheet").
KB_STATUS: dict[str, str] = {"backend": "", "reason": ""}


_KB_LOCK = threading.Lock()


def get_kb() -> SheetKB:
    """One knowledge base for the process. The lock stops the health check and the warm-up thread from opening it
    twice at the same moment (review, 10 Dec 2026: that crashed the warm-up with a half-imported openpyxl)."""
    with _KB_LOCK:
        return _open_kb()


get_kb.cache_clear = lambda: _open_kb.cache_clear()   # tests reset it as before


@lru_cache(maxsize=1)
def _open_kb() -> SheetKB:
    """PRAMANA_KB=auto: Neo4j when configured, else the sheet (the reason is recorded, never silent);
    neo4j: Neo4j or an error; sheet: always the sheet."""
    s = get_settings()
    if s.kb not in ("auto", "neo4j", "sheet"):
        raise ValueError(f"PRAMANA_KB must be auto, neo4j or sheet, not {s.kb!r}")
    if s.kb == "neo4j" and not s.use_graph:
        raise RuntimeError("PRAMANA_KB=neo4j but NEO4J_URI / NEO4J_PASSWORD are not set")
    if s.use_graph:
        try:
            kb = Neo4jKB(s)
            KB_STATUS.update(backend="neo4j", reason="connected")   # the host name is not shown to visitors
            return kb
        except Exception as e:  # noqa: BLE001 - in auto mode fall back so the app still answers
            if s.kb == "neo4j":
                raise RuntimeError(f"PRAMANA_KB=neo4j but Neo4j is unreachable: {e}") from e
            log.warning("Neo4j unavailable (%s); using the data sheet instead", e)
            KB_STATUS.update(backend="sheet", reason=f"Neo4j unreachable: {type(e).__name__}")
            return SheetKB()
    KB_STATUS.update(backend="sheet", reason="PRAMANA_KB=sheet" if s.kb == "sheet" else "Neo4j not configured")
    return SheetKB()


def kb_status(open_kb: bool = True) -> dict[str, str]:
    """Backend + reason; opens the knowledge base first if nothing has asked for it yet (unless open_kb=False,
    as for the health check, which must answer at once while the server starts)."""
    if open_kb:
        get_kb()
    return dict(KB_STATUS)
