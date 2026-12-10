"""Build the Neo4j knowledge base from the data sheet.

    python pipeline/build_kb.py --check     # validate the sheet only (no database needed)
    python pipeline/build_kb.py             # validate, then (re)load Neo4j

Connection settings (environment variables, or `.env` in the repo root):
    NEO4J_URI (e.g. neo4j+s://<id>.databases.neo4j.io for AuraDB), NEO4J_USER or NEO4J_USERNAME (default neo4j),
    NEO4J_PASSWORD (required for loading), NEO4J_DATABASE (default neo4j)

Every node this script creates carries the label :KB. A reload deletes ONLY :KB nodes,
so anything else in the database is left alone.
"""
import argparse
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SHEET = ROOT / "data" / "medhya_kb.xlsx"

TABS = {
    "dravyas": ["dravya_id", "name_iast", "name_dev", "botanical_name", "core", "note"],
    "sources": ["source_id", "name", "type", "edition_or_link", "note"],
    "synonyms": ["syn_id", "dravya_id", "synonym_iast", "synonym_dev", "source_id", "verse_ref", "meaning",
                 "shared_with"],
    "prescriptions": ["rx_id", "formulation", "dravya_id", "plant_parts", "kalpana", "anupana", "dose_note",
                      "indications", "special_note", "source_id", "verse_ref", "verse_dev", "translation"],
    "properties": ["claim_id", "dravya_id", "plant_part", "property_type", "value", "context_kalpana",
                   "source_id", "verse_ref", "verse_dev", "translation", "item_note"],
    "indications": ["ind_id", "dravya_id", "condition", "faculty_affected", "source_id", "verse_ref",
                    "verse_dev", "legacy_note"],
}
# Tabs checked and loaded only when the sheet has them (PLAN §4: cautions, cited like any fact)
OPTIONAL_TABS = {
    "cautions": ["caution_id", "dravya_id", "caution", "population", "kind", "source_id", "verse_ref", "citation",
                 "note"],
}
WORKFLOW = ["entered_by", "status", "checked_by", "check_note", "vari_decision", "vari_note"]
CLAIM_TABS = {"synonyms": "syn_id", "prescriptions": "rx_id", "properties": "claim_id", "indications": "ind_id"}

# property_type -> node label for its values
VALUE_LABEL = {"rasa": "Rasa", "guna": "Guna", "virya": "Virya", "vipaka": "Vipaka",
               "prabhava": "Prabhava", "karma": "Karma", "dosha_karma": "DoshaKarma"}

# Framework knowledge (textbook-level; confirm with VARI before using in conclusions)
GUNA_OPPOSITES = [("guru", "laghu"), ("manda", "tīkṣṇa"), ("śīta", "uṣṇa"), ("snigdha", "rūkṣa"),
                  ("ślakṣṇa", "khara"), ("sāndra", "drava"), ("mṛdu", "kaṭhina"), ("sthira", "sara"),
                  ("sūkṣma", "sthūla"), ("viśada", "picchila")]
VIRYA_OPPOSITES = [("śīta", "uṣṇa")]
# Pañcavidha kaṣāya kalpanā, strongest first (Caraka Sū 4 – confirm exact verse)
PANCAVIDHA_RANK = {"svarasa": 1, "kalka": 2, "kvātha": 3, "hima": 4, "phāṇṭa": 5}


def split_list(s):
    return [x.strip() for x in str(s).split(",") if x.strip()]


# ------------------------------------------------------------------ validation
def load_sheet(path):
    xl = pd.read_excel(path, sheet_name=None, dtype=str)
    data = {}
    for k, v in xl.items():
        v = v.fillna("")
        # NFC: a value pasted as NFD (macOS) would miss the vocab and the opposite pairs below (review, 10 Dec 2026)
        data[k] = v.apply(lambda col: col.map(lambda x: unicodedata.normalize("NFC", x).strip())) if len(v) else v
    return data


def read_vocab(df):
    vocab = {}
    for col in df.columns:
        vocab[col] = {v for v in df[col] if v}
    return vocab


def validate(data):
    errors, warnings = [], []
    for tab, cols in TABS.items():
        need = cols + (WORKFLOW if tab in CLAIM_TABS else [])
        if tab not in data:
            errors.append(f"missing tab '{tab}'")
            continue
        missing = [c for c in need if c not in data[tab].columns]
        if missing:
            errors.append(f"{tab}: missing columns {missing}")
    if "vocab" not in data:
        errors.append("missing tab 'vocab'")
    if errors:
        return errors, warnings, {}

    vocab = read_vocab(data["vocab"])
    dravyas = set(data["dravyas"]["dravya_id"])
    sources = set(data["sources"]["source_id"])

    def check_ids(tab, idcol):
        df = data[tab]
        blank = df[df[idcol] == ""]
        for i in blank.index:
            errors.append(f"{tab} row {i + 2}: empty {idcol}")
        for v, n in Counter(df[idcol][df[idcol] != ""]).items():
            if n > 1:
                errors.append(f"{tab}: duplicate {idcol} '{v}' ({n} times)")

    check_ids("dravyas", "dravya_id")
    check_ids("sources", "source_id")

    def in_vocab(tab, row, col, value, key):
        if value and value not in vocab.get(key, set()):
            errors.append(f"{tab} row {row}: {col}='{value}' not in vocab '{key}'")

    for tab, idcol in CLAIM_TABS.items():
        check_ids(tab, idcol)
        for i, r in data[tab].iterrows():
            row = i + 2
            if r["dravya_id"] not in dravyas:
                errors.append(f"{tab} row {row}: unknown dravya_id '{r['dravya_id']}'")
            if r["source_id"] and r["source_id"] not in sources:
                errors.append(f"{tab} row {row}: unknown source_id '{r['source_id']}'")
            in_vocab(tab, row, "status", r["status"], "status")
            in_vocab(tab, row, "vari_decision", r["vari_decision"], "vari_decision")
            if not r["status"]:
                errors.append(f"{tab} row {row}: empty status")
            if not r["source_id"] or not r["verse_ref"]:
                warnings.append(f"{tab} {r[idcol]}: no source/verse yet")
            elif "TBD" in r["verse_ref"]:
                warnings.append(f"{tab} {r[idcol]}: verse number TBD")

    # one id space in the graph (Claim.id is unique across all claim types): a clash would break the load halfway
    seen: dict[str, str] = {}
    id_tabs = dict(CLAIM_TABS)
    if "cautions" in data and "caution_id" in data["cautions"].columns:
        id_tabs["cautions"] = "caution_id"     # loaded as :Claim:CautionClaim, so the same id space
    for tab, idcol in id_tabs.items():
        for v in data[tab][idcol]:
            if v and v in seen and seen[v] != tab:
                errors.append(f"{tab}: {idcol} '{v}' is also used in {seen[v]}")
            seen.setdefault(v, tab)
    if "synonyms" in data:
        for i, r in data["synonyms"].iterrows():
            if not str(r.get("synonym_iast", "")).strip():
                errors.append(f"synonyms row {i + 2}: empty synonym_iast")
    # CLAUDE.md rule 2: an agent's row is a draft until a person checks it
    for tab in CLAIM_TABS:
        df = data[tab]
        if "entered_by" in df.columns and "checked_by" in df.columns:
            for i, r in df.iterrows():
                if r["status"] in ("accepted", "edited", "self_checked") and not str(r["checked_by"]).strip():
                    errors.append(f"{tab} row {i + 2}: status '{r['status']}' but checked_by is empty")

    for i, r in data["properties"].iterrows():
        row = i + 2
        t = r["property_type"]
        if t not in VALUE_LABEL:
            errors.append(f"properties row {row}: property_type '{t}' must be one of {list(VALUE_LABEL)}")
        elif t != "prabhava":
            in_vocab("properties", row, "value", r["value"], t)
        if not r["value"]:
            errors.append(f"properties row {row}: empty value")
        in_vocab("properties", row, "plant_part", r["plant_part"], "plant_part")
        in_vocab("properties", row, "context_kalpana", r["context_kalpana"], "kalpana")

    for i, r in data["prescriptions"].iterrows():
        row = i + 2
        in_vocab("prescriptions", row, "kalpana", r["kalpana"], "kalpana")
        in_vocab("prescriptions", row, "anupana", r["anupana"], "anupana")
        for p in split_list(r["plant_parts"]):
            in_vocab("prescriptions", row, "plant_parts", p, "plant_part")
        for k in split_list(r["indications"]):
            in_vocab("prescriptions", row, "indications", k, "karma")

    for i, r in data["indications"].iterrows():
        in_vocab("indications", i + 2, "faculty_affected", r["faculty_affected"], "faculty")
        if not r["condition"]:
            errors.append(f"indications row {i + 2}: empty condition")

    if "cautions" in data:
        df = data["cautions"]
        missing = [c for c in OPTIONAL_TABS["cautions"] + WORKFLOW if c not in df.columns]
        if missing:
            errors.append(f"cautions: missing columns {missing}")
            return errors, warnings, vocab
        check_ids("cautions", "caution_id")
        for i, r in df.iterrows():
            row = i + 2
            if r["dravya_id"] not in dravyas:
                errors.append(f"cautions row {row}: unknown dravya_id '{r['dravya_id']}'")
            if r["source_id"] and r["source_id"] not in sources:
                errors.append(f"cautions row {row}: unknown source_id '{r['source_id']}'")
            in_vocab("cautions", row, "status", r["status"], "status")
            if not r["status"]:
                errors.append(f"cautions row {row}: empty status")
            if not r["caution"]:
                errors.append(f"cautions row {row}: empty caution")
            if not (r["source_id"] or r["citation"]):
                warnings.append(f"cautions {r['caution_id']}: no source or citation yet")
    return errors, warnings, vocab


# ---------------------------------------------------------------------- loading
def workflow_props(r):
    """Review workflow + the claim's own source, so a claim keeps its source even when it has no verse node."""
    return {**{c: r[c] for c in WORKFLOW}, "source_id": r.get("source_id", ""), "verse_ref": r.get("verse_ref", "")}


def verse_key(r):
    return f"{r['source_id']}|{r['verse_ref']}" if r["source_id"] and r["verse_ref"] else ""


def load(data, vocab, include_rejected):
    from neo4j import GraphDatabase

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))   # run as a script: make the pramana package importable
    from pramana.config import get_settings   # reads .env too; the same settings the app uses
    s = get_settings()
    uri, user, pwd, db = s.neo4j_uri or "bolt://localhost:7687", s.neo4j_user, s.neo4j_password, s.neo4j_database
    if not pwd:
        sys.exit("Set NEO4J_PASSWORD (and NEO4J_URI / NEO4J_USER) in .env or the environment before loading.")

    keep = (lambda df: df) if include_rejected else (lambda df: df[df["status"] != "rejected"])
    driver = GraphDatabase.driver(uri, auth=(user, pwd))
    driver.verify_connectivity()

    def run(query, **params):
        driver.execute_query(query, database_=db, **params)

    def rows(df):
        return df.to_dict("records")

    print(f"connected to {uri} (database '{db}')")
    run("MATCH (n:KB) DETACH DELETE n")
    for label, key in [("Dravya", "id"), ("Text", "id"), ("Verse", "key"), ("Claim", "id"),
                       ("Value", "key"), ("Kalpana", "name"), ("PlantPart", "name"), ("Anupana", "name"),
                       ("Faculty", "name"), ("Condition", "name"), ("Name", "iast"), ("Formulation", "name")]:
        run(f"CREATE CONSTRAINT kb_{label.lower()}_{key} IF NOT EXISTS FOR (n:{label}) REQUIRE n.{key} IS UNIQUE")

    # ---- framework layer: vocabulary nodes
    for t, label in VALUE_LABEL.items():
        if t == "prabhava":
            continue
        run(f"UNWIND $vals AS v MERGE (n:KB:Value:{label} {{key: $t + '|' + v}}) SET n.value = v, n.type = $t",
            vals=sorted(vocab.get(t, [])), t=t)
    for a, b in GUNA_OPPOSITES:
        run("MATCH (x:Guna {key:'guna|'+$a}), (y:Guna {key:'guna|'+$b}) MERGE (x)-[:OPPOSITE_OF]->(y)", a=a, b=b)
    for a, b in VIRYA_OPPOSITES:
        run("MATCH (x:Virya {key:'virya|'+$a}), (y:Virya {key:'virya|'+$b}) MERGE (x)-[:OPPOSITE_OF]->(y)",
            a=a, b=b)
    run("UNWIND $vals AS v MERGE (k:KB:Kalpana {name: v}) "
        "SET k.pancavidha_rank = $rank[v]", vals=sorted(vocab.get("kalpana", [])), rank=PANCAVIDHA_RANK)
    for key, label in [("plant_part", "PlantPart"), ("anupana", "Anupana"), ("faculty", "Faculty")]:
        run(f"UNWIND $vals AS v MERGE (:KB:{label} {{name: v}})", vals=sorted(vocab.get(key, [])))

    # ---- herbs, texts, verses
    run("UNWIND $rows AS r MERGE (d:KB:Dravya {id: r.dravya_id}) "
        "SET d.name_iast = r.name_iast, d.name_dev = r.name_dev, d.botanical = r.botanical_name, "
        "d.core = (r.core = 'yes'), d.note = r.note", rows=rows(data["dravyas"]))
    run("UNWIND $rows AS r MERGE (t:KB:Text {id: r.source_id}) "
        "SET t.name = r.name, t.type = r.type, t.edition = r.edition_or_link, t.note = r.note",
        rows=rows(data["sources"]))
    verses = {}
    for tab in list(CLAIM_TABS) + [t for t in OPTIONAL_TABS if t in data]:
        for r in rows(data[tab]):
            k = verse_key(r)
            if not k:
                continue
            v = verses.setdefault(k, {"key": k, "source_id": r["source_id"], "ref": r["verse_ref"],
                                      "text_dev": "", "translation": ""})
            v["text_dev"] = v["text_dev"] or r.get("verse_dev", "")
            v["translation"] = v["translation"] or r.get("translation", "")
    run("UNWIND $rows AS r MATCH (t:Text {id: r.source_id}) MERGE (v:KB:Verse {key: r.key}) "
        "SET v.source_id = r.source_id, v.ref = r.ref, v.text_dev = r.text_dev, v.translation = r.translation "
        "MERGE (v)-[:IN_TEXT]->(t)",
        rows=list(verses.values()))

    def claim_rows(tab, idcol):
        out = []
        for r in rows(keep(data[tab])):
            d = dict(r)
            d["id"] = r[idcol]
            d["vkey"] = verse_key(r)
            d["wf"] = workflow_props(r)
            out.append(d)
        return out

    link_common = ("WITH c, r MATCH (d:Dravya {id: r.dravya_id}) MERGE (c)-[:OF_DRAVYA]->(d) "
                   "WITH c, r OPTIONAL MATCH (v:Verse {key: r.vkey}) "
                   "FOREACH (_ IN CASE WHEN v IS NULL THEN [] ELSE [1] END | MERGE (c)-[:STATED_IN]->(v))")

    # ---- synonyms
    run("UNWIND $rows AS r MERGE (c:KB:Claim:SynonymClaim {id: r.id}) SET c += r.wf, "
        "c.meaning = r.meaning, c.shared_with = r.shared_with "
        "MERGE (n:KB:Name {iast: r.synonym_iast}) SET n.dev = r.synonym_dev MERGE (c)-[:NAME]->(n) "
        + link_common, rows=claim_rows("synonyms", "syn_id"))

    # ---- properties
    prows = claim_rows("properties", "claim_id")
    for r in prows:
        r["vkey_value"] = f"{r['property_type']}|{r['value']}"
    for t, label in VALUE_LABEL.items():
        subset = [r for r in prows if r["property_type"] == t]
        if not subset:
            continue
        run(f"UNWIND $rows AS r MERGE (c:KB:Claim:PropertyClaim {{id: r.id}}) SET c += r.wf, "
            f"c.property_type = r.property_type, c.value = r.value, c.item_note = r.item_note "
            f"MERGE (val:KB:Value:{label} {{key: r.vkey_value}}) SET val.value = r.value, val.type = r.property_type "
            f"MERGE (c)-[:CLAIMS_VALUE]->(val) "
            f"WITH c, r OPTIONAL MATCH (p:PlantPart {{name: r.plant_part}}) "
            f"FOREACH (_ IN CASE WHEN p IS NULL THEN [] ELSE [1] END | MERGE (c)-[:OF_PART]->(p)) "
            f"WITH c, r OPTIONAL MATCH (k:Kalpana {{name: r.context_kalpana}}) "
            f"FOREACH (_ IN CASE WHEN k IS NULL THEN [] ELSE [1] END | MERGE (c)-[:IN_KALPANA]->(k)) "
            + link_common, rows=subset)

    # ---- prescriptions
    rx = claim_rows("prescriptions", "rx_id")
    for r in rx:
        r["parts"] = split_list(r["plant_parts"])
        r["effects"] = split_list(r["indications"])
    run("UNWIND $rows AS r MERGE (c:KB:Claim:Prescription {id: r.id}) SET c += r.wf, "
        "c.dose_note = r.dose_note, c.special_note = r.special_note "
        "WITH c, r OPTIONAL MATCH (k:Kalpana {name: r.kalpana}) "
        "FOREACH (_ IN CASE WHEN k IS NULL THEN [] ELSE [1] END | MERGE (c)-[:HAS_KALPANA]->(k)) "
        "WITH c, r OPTIONAL MATCH (a:Anupana {name: r.anupana}) "
        "FOREACH (_ IN CASE WHEN a IS NULL THEN [] ELSE [1] END | MERGE (c)-[:HAS_ANUPANA]->(a)) "
        "WITH c, r FOREACH (p IN r.parts | MERGE (pp:KB:PlantPart {name: p}) MERGE (c)-[:USES_PART]->(pp)) "
        "WITH c, r FOREACH (e IN r.effects | MERGE (kv:KB:Value:Karma {key: 'karma|' + e}) "
        "  SET kv.value = e, kv.type = 'karma' MERGE (c)-[:HAS_INDICATION]->(kv)) "
        "WITH c, r FOREACH (_ IN CASE WHEN r.formulation = '' THEN [] ELSE [1] END | "
        "  MERGE (f:KB:Formulation {name: r.formulation}) MERGE (c)-[:IN_FORMULATION]->(f)) "
        + link_common, rows=rx)

    # ---- indications
    run("UNWIND $rows AS r MERGE (c:KB:Claim:IndicationClaim {id: r.id}) SET c += r.wf, "
        "c.faculty = r.faculty_affected, c.legacy_note = r.legacy_note "
        "MERGE (cond:KB:Condition {name: r.condition}) MERGE (c)-[:TREATS]->(cond) "
        "WITH c, r, cond OPTIONAL MATCH (f:Faculty {name: r.faculty_affected}) "
        "FOREACH (_ IN CASE WHEN f IS NULL THEN [] ELSE [1] END | MERGE (cond)-[:AFFECTS]->(f)) "
        + link_common, rows=claim_rows("indications", "ind_id"))

    # ---- cautions (optional tab)
    if "cautions" in data:
        run("UNWIND $rows AS r MERGE (c:KB:Claim:CautionClaim {id: r.id}) SET c += r.wf, "
            "c.caution = r.caution, c.population = r.population, c.kind = r.kind, c.citation = r.citation, "
            "c.note = r.note "
            "WITH c, r MATCH (d:Dravya {id: r.dravya_id}) MERGE (d)-[:HAS_CAUTION]->(c) "
            "WITH c, r OPTIONAL MATCH (v:Verse {key: r.vkey}) "
            "FOREACH (_ IN CASE WHEN v IS NULL THEN [] ELSE [1] END | MERGE (c)-[:STATED_IN]->(v))",
            rows=claim_rows("cautions", "caution_id"))

    records, _, _ = driver.execute_query(
        "MATCH (n:KB) UNWIND labels(n) AS l WITH l WHERE l <> 'KB' RETURN l AS label, count(*) AS n "
        "ORDER BY label", database_=db)
    print("loaded:", ", ".join(f"{r['label']}={r['n']}" for r in records))
    records, _, _ = driver.execute_query(
        "MATCH (:KB)-[r]->(:KB) RETURN type(r) AS rel, count(*) AS n ORDER BY rel", database_=db)
    print("relationships:", ", ".join(f"{r['rel']}={r['n']}" for r in records))
    driver.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sheet", default=str(DEFAULT_SHEET), help="path to the .xlsx exported from Google Sheets")
    ap.add_argument("--check", action="store_true", help="validate only, do not touch the database")
    ap.add_argument("--include-rejected", action="store_true", help="also load rows with status 'rejected'")
    ap.add_argument("--show-warnings", action="store_true", help="list every warning, not just the count")
    args = ap.parse_args()

    data = load_sheet(args.sheet)
    errors, warnings, vocab = validate(data)
    for tab in list(CLAIM_TABS) + list(OPTIONAL_TABS):
        if tab in data and "status" in data[tab]:
            print(f"{tab:14} {len(data[tab]):4} rows  " +
                  "  ".join(f"{k}={v}" for k, v in sorted(Counter(data[tab]['status']).items())))
    print(f"\n{len(warnings)} warnings" + ("" if args.show_warnings else " (use --show-warnings to list)"))
    if args.show_warnings:
        for w in warnings:
            print("  WARN ", w)
    if errors:
        print(f"\n{len(errors)} ERRORS – fix these in the sheet:")
        for e in errors:
            print("  ERROR", e)
        sys.exit(1)
    print("sheet OK")
    if not args.check:
        load(data, vocab, args.include_rejected)


if __name__ == "__main__":
    main()
