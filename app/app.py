"""Medhya Rasāyana Knowledge Base – viewer for the team and VARI experts.

    pip install -r requirements-viewer.txt && streamlit run app/app.py

Reads from Neo4j with the same settings as the app and pipeline/build_kb.py (NEO4J_* in `.env` or the environment).
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from neo4j import GraphDatabase

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pramana.config import get_settings  # noqa: E402 - reads .env, same settings as the app

S = get_settings()

st.set_page_config(page_title="Medhya Rasāyana KB", page_icon="🌿", layout="wide")

STATUS_BADGE = {
    "accepted": "✅ accepted", "edited": "✏️ edited", "self_checked": "☑️ self-checked",
    "draft": "📝 draft", "draft_llm": "🤖 draft (AI)", "uncertain": "❓ uncertain", "legacy_unsourced": "⚠️ no source",
    "rejected": "❌ rejected",
}
PROPERTY_ORDER = ["rasa", "guna", "virya", "vipaka", "prabhava", "karma", "dosha_karma"]
PROPERTY_LABEL = {"rasa": "Rasa", "guna": "Guṇa", "virya": "Vīrya", "vipaka": "Vipāka",
                  "prabhava": "Prabhāva", "karma": "Karma (actions)", "dosha_karma": "Doṣa karma"}


@st.cache_resource
def get_driver():
    driver = GraphDatabase.driver(S.neo4j_uri or "bolt://localhost:7687", auth=(S.neo4j_user, S.neo4j_password))
    driver.verify_connectivity()
    return driver


@st.cache_data(ttl=60)
def q(query, **params):
    records, _, _ = get_driver().execute_query(
        query, database_=S.neo4j_database, **params)
    df = pd.DataFrame([r.data() for r in records])
    # Neo4j nulls -> empty strings, so missing values display as blank, not 'nan'
    return df.astype(object).where(df.notna(), "") if not df.empty else df


def badge(s):
    return STATUS_BADGE.get(s, s)


# ------------------------------------------------------------------ connection
try:
    get_driver()
except Exception as e:  # noqa: BLE001 – show any connection problem to the user
    st.error(f"Cannot connect to Neo4j: {e}\n\nStart Neo4j, set NEO4J_PASSWORD, and run "
             "`python pipeline/build_kb.py` first.")
    st.stop()

st.title("🌿 Medhya Rasāyana Knowledge Base")
st.caption("Every statement is linked to the verse it comes from. "
           "Status: ✅ accepted · ☑️ self-checked · 📝 draft · ❓ needs expert decision · ⚠️ no source yet")

with st.sidebar:
    st.header("Filters")
    hide_unsourced = st.checkbox("Hide facts without a source", value=False)
    if st.button("🔄 Reload data"):
        st.cache_data.clear()
        st.rerun()
    counts = q("MATCH (c:Claim) WHERE NOT c:CautionClaim RETURN c.status AS status, count(*) AS n ORDER BY n DESC")
    if not counts.empty:
        st.subheader("Facts by status")
        st.dataframe(counts.assign(status=counts["status"].map(badge)), hide_index=True)

dravyas = q("MATCH (d:Dravya) RETURN d.id AS id, d.name_iast AS iast, d.name_dev AS dev, "
            "d.botanical AS botanical, d.core AS core, d.note AS note ORDER BY d.core DESC, d.name_iast")
if dravyas.empty:
    st.warning("The database is empty. Run `python pipeline/build_kb.py`.")
    st.stop()
label_of = {r.id: f"{r.iast} ({r.dev})" for r in dravyas.itertuples()}

tab_herb, tab_cmp, tab_verse, tab_issues, tab_ind, tab_caution, tab_graph = st.tabs(
    ["🌱 Herb card", "⚖️ Compare prescriptions", "📜 Verses", "🔍 Disagreements & gaps",
     "🧠 Indications", "⚠️ Cautions", "🕸️ Graph"])

# ------------------------------------------------------------------- herb card
with tab_herb:
    core_ids = dravyas[dravyas["core"]]["id"].tolist()
    pick = st.selectbox("Herb", dravyas["id"].tolist(), format_func=lambda i: label_of[i],
                        index=0 if core_ids else 0)
    d = dravyas.set_index("id").loc[pick]
    st.subheader(f"{d['iast']} · {d['dev']}")
    st.write(f"**Botanical name (draft):** *{d['botanical']}*")
    if d["note"]:
        st.warning(d["note"])

    syn = q("MATCH (c:SynonymClaim)-[:OF_DRAVYA]->(:Dravya {id:$id}), (c)-[:NAME]->(n:Name) "
            "OPTIONAL MATCH (c)-[:STATED_IN]->(v:Verse)-[:IN_TEXT]->(t:Text) "
            "RETURN n.iast AS name, n.dev AS devanagari, t.name AS text, v.ref AS verse, c.meaning AS meaning, "
            "c.status AS status, c.check_note AS note ORDER BY name", id=pick)
    st.markdown("#### Names (paryāya)")
    if syn.empty:
        st.info("No synonyms recorded yet.")
    else:
        st.dataframe(syn.assign(status=syn["status"].map(badge)), hide_index=True)

    props = q("MATCH (c:PropertyClaim)-[:OF_DRAVYA]->(:Dravya {id:$id}) "
              "OPTIONAL MATCH (c)-[:STATED_IN]->(v:Verse)-[:IN_TEXT]->(t:Text) "
              "OPTIONAL MATCH (c)-[:OF_PART]->(p:PlantPart) OPTIONAL MATCH (c)-[:IN_KALPANA]->(k:Kalpana) "
              "RETURN c.property_type AS type, c.value AS value, t.name AS text, v.ref AS verse, "
              "p.name AS part, k.name AS kalpana, c.status AS status, c.item_note AS item_note, "
              "c.check_note AS check_note, v.text_dev AS verse_text, v.translation AS translation", id=pick)
    st.markdown("#### Properties (rasa pañcaka & karma)")
    if props.empty:
        st.info("No property recorded yet for this herb – this is a **gap**.")
    else:
        for t in PROPERTY_ORDER:
            sub = props[props["type"] == t]
            if sub.empty:
                if t in ("rasa", "guna", "virya", "vipaka"):
                    st.markdown(f"**{PROPERTY_LABEL[t]}:** — *(gap: no source records this yet)*")
                continue
            parts = []
            for value, g in sub.groupby("value", sort=False):
                srcs = "; ".join(sorted({f"{r.text or '?'}" + (f" [{r.part}]" if r.part else "")
                                         + (f" [in {r.kalpana}]" if r.kalpana else "") for r in g.itertuples()}))
                parts.append(f"**{value}** <span style='color:gray'>({srcs})</span>")
            st.markdown(f"**{PROPERTY_LABEL[t]}:** " + " · ".join(parts), unsafe_allow_html=True)
        with st.expander("📜 Show every statement with its verse"):
            for (text, verse), g in props.groupby(["text", "verse"], dropna=False, sort=False):
                first = g.iloc[0]
                st.markdown(f"**{text} – {verse}**")
                if first["verse_text"]:
                    st.markdown(f"> {first['verse_text']}")
                if first["translation"]:
                    st.caption(first["translation"])
                st.dataframe(g[["type", "value", "part", "kalpana", "status", "item_note", "check_note"]]
                             .assign(status=g["status"].map(badge)), hide_index=True)

# ------------------------------------------------------------- compare
with tab_cmp:
    st.markdown("#### Classical prescriptions: same formulation, different herbs and kalpanā")
    rx = q("MATCH (c:Prescription)-[:OF_DRAVYA]->(d:Dravya) "
           "OPTIONAL MATCH (c)-[:STATED_IN]->(v:Verse)-[:IN_TEXT]->(t:Text) "
           "OPTIONAL MATCH (c)-[:HAS_KALPANA]->(k:Kalpana) OPTIONAL MATCH (c)-[:HAS_ANUPANA]->(a:Anupana) "
           "OPTIONAL MATCH (c)-[:USES_PART]->(p:PlantPart) OPTIONAL MATCH (c)-[:IN_FORMULATION]->(f:Formulation) "
           "WITH c, d, v, t, k, a, f, collect(DISTINCT p.name) AS parts "
           "OPTIONAL MATCH (c)-[:HAS_INDICATION]->(e:Karma) "
           "RETURN f.name AS formulation, t.name AS text, v.ref AS verse, d.name_iast AS herb, k.name AS kalpana, "
           "toString(k.pancavidha_rank) AS potency_rank, a.name AS anupana, parts, collect(e.value) AS effects, "
           "c.dose_note AS dose_note, c.special_note AS special, c.status AS status, c.check_note AS note "
           "ORDER BY text, herb")
    if rx.empty:
        st.info("No prescriptions recorded yet.")
    else:
        rx["parts"] = rx["parts"].map(lambda x: ", ".join(x))
        rx["effects"] = rx["effects"].map(lambda x: ", ".join(sorted(x)))
        rx["status"] = rx["status"].map(badge)
        for text, g in rx.groupby("text", sort=False):
            st.markdown(f"**{text} – {g['verse'].iloc[0]}**")
            st.dataframe(g.drop(columns=["text", "verse", "formulation"]), hide_index=True)
        st.caption("potency_rank: position in the pañcavidha kaṣāya kalpanā order "
                   "(1 = svarasa, strongest … 5 = phāṇṭa), per Caraka Sū 4 – to be confirmed.")

    st.markdown("#### Properties side by side (all sources)")
    side = q("MATCH (c:PropertyClaim)-[:OF_DRAVYA]->(d:Dravya {core:true}) "
             "WHERE c.property_type IN ['rasa','guna','virya','vipaka'] "
             "RETURN d.name_iast AS herb, c.property_type AS type, collect(DISTINCT c.value) AS values")
    if not side.empty:
        side["values"] = side["values"].map(lambda x: ", ".join(sorted(x)))
        table = side.pivot(index="herb", columns="type", values="values").reindex(
            columns=["rasa", "guna", "virya", "vipaka"])
        core_names = dravyas[dravyas["core"]]["iast"].tolist()
        table = table.reindex(core_names).fillna("— gap —")
        st.dataframe(table)

# --------------------------------------------------------------------- verses
with tab_verse:
    texts = q("MATCH (v:Verse)-[:IN_TEXT]->(t:Text) RETURN DISTINCT t.id AS id, t.name AS name ORDER BY name")
    if texts.empty:
        st.info("No verses yet.")
    else:
        tid = st.selectbox("Text", texts["id"].tolist(),
                           format_func=lambda i: texts.set_index("id").loc[i, "name"])
        vs = q("MATCH (v:Verse)-[:IN_TEXT]->(:Text {id:$id}) "
               "OPTIONAL MATCH (c:Claim)-[:STATED_IN]->(v) OPTIONAL MATCH (c)-[:OF_DRAVYA]->(d:Dravya) "
               "OPTIONAL MATCH (c)-[:CLAIMS_VALUE]->(val) OPTIONAL MATCH (c)-[:TREATS]->(cond:Condition) "
               "OPTIONAL MATCH (c)-[:NAME]->(n:Name) OPTIONAL MATCH (c)-[:HAS_KALPANA]->(k:Kalpana) "
               "RETURN v.ref AS verse, v.text_dev AS text_dev, v.translation AS translation, "
               "collect(DISTINCT {herb: d.name_iast, kind: [l IN labels(c) WHERE NOT l IN ['KB','Claim']][0], "
               "fact: coalesce(c.property_type + ' = ' + val.value, 'treats ' + cond.name, 'name: ' + n.iast, "
               "'kalpanā: ' + k.name), status: c.status}) AS facts ORDER BY verse", id=tid)
        for r in vs.itertuples():
            with st.expander(f"{r.verse}  ·  {len(r.facts)} facts"):
                if r.text_dev:
                    st.markdown(f"> {r.text_dev}")
                if r.translation:
                    st.caption(r.translation)
                f = pd.DataFrame(r.facts)
                if not f.empty:
                    f["status"] = f["status"].map(badge)
                    st.dataframe(f, hide_index=True)

# ------------------------------------------------------------ issues (rules)
with tab_issues:
    st.markdown("#### R1 · Sources disagree (opposite guṇa / vīrya for the same herb and plant part)")
    conflicts = q("MATCH (d:Dravya)<-[:OF_DRAVYA]-(c1:PropertyClaim)-[:CLAIMS_VALUE]->(x)-[:OPPOSITE_OF]-(y)"
                  "<-[:CLAIMS_VALUE]-(c2:PropertyClaim)-[:OF_DRAVYA]->(d) "
                  "WHERE c1.id < c2.id AND c1.status <> 'rejected' AND c2.status <> 'rejected' "
                  "AND c1.property_type = c2.property_type "
                  "OPTIONAL MATCH (c1)-[:OF_PART]->(p1) OPTIONAL MATCH (c2)-[:OF_PART]->(p2) "
                  "WITH d, c1, c2, x, y, p1, p2 WHERE coalesce(p1.name,'') = coalesce(p2.name,'') "
                  "MATCH (c1)-[:STATED_IN]->(v1)-[:IN_TEXT]->(t1), (c2)-[:STATED_IN]->(v2)-[:IN_TEXT]->(t2) "
                  "OPTIONAL MATCH (c1)-[:IN_KALPANA]->(k1) OPTIONAL MATCH (c2)-[:IN_KALPANA]->(k2) "
                  "RETURN d.name_iast AS herb, c1.property_type AS property, "
                  "x.value + ' (' + t1.name + coalesce(', in ' + k1.name, '') + ')' AS view_1, "
                  "y.value + ' (' + t2.name + coalesce(', in ' + k2.name, '') + ')' AS view_2 "
                  "ORDER BY herb, property")
    if conflicts.empty:
        st.success("No opposite values found.")
    else:
        st.dataframe(conflicts.drop_duplicates(), hide_index=True)
        st.caption("Keep every view. Note when one view refers to a specific kalpanā or plant part.")

    st.markdown("#### R2 · Gaps (core herbs with no source for rasa / guṇa / vīrya / vipāka)")
    gaps = q("MATCH (d:Dravya {core:true}) UNWIND ['rasa','guna','virya','vipaka'] AS t "
             "OPTIONAL MATCH (c:PropertyClaim {property_type:t})-[:OF_DRAVYA]->(d) "
             "WITH d, t, count(c) AS n WHERE n = 0 RETURN d.name_iast AS herb, t AS missing ORDER BY herb")
    if gaps.empty:
        st.success("No gaps.")
    else:
        st.dataframe(gaps.groupby("herb")["missing"].apply(", ".join).reset_index(), hide_index=True)

    st.markdown("#### For the VARI meeting · items marked ❓ uncertain")
    unc = q("MATCH (c:Claim {status:'uncertain'})-[:OF_DRAVYA]->(d:Dravya) "
            "OPTIONAL MATCH (c)-[:STATED_IN]->(v:Verse)-[:IN_TEXT]->(t:Text) "
            "RETURN d.name_iast AS herb, [l IN labels(c) WHERE NOT l IN ['KB','Claim']][0] AS kind, t.name AS text, "
            "coalesce(c.check_note, '') + CASE WHEN coalesce(c.item_note,'') CONTAINS 'UNCERTAIN' "
            "THEN ' | ' + c.item_note ELSE '' END AS question, count(*) AS facts "
            "ORDER BY herb, kind")
    if unc.empty:
        st.success("Nothing marked uncertain.")
    else:
        st.dataframe(unc, hide_index=True)

# ------------------------------------------------------------- indications
with tab_ind:
    st.markdown("#### Which herb treats which condition (and which faculty it affects)")
    where = "WHERE c.status <> 'legacy_unsourced'" if hide_unsourced else ""
    ind = q("MATCH (c:IndicationClaim)-[:OF_DRAVYA]->(d:Dravya), (c)-[:TREATS]->(cond:Condition) "
            f"{where} OPTIONAL MATCH (c)-[:STATED_IN]->(v:Verse)-[:IN_TEXT]->(t:Text) "
            "RETURN d.name_iast AS herb, cond.name AS condition, c.faculty AS faculty, t.name AS text, "
            "v.ref AS verse, c.status AS status, c.legacy_note AS legacy_note ORDER BY herb, condition")
    if ind.empty:
        st.info("No indications.")
    else:
        herbs = st.multiselect("Herbs", sorted(ind["herb"].unique()))
        view = ind[ind["herb"].isin(herbs)] if herbs else ind
        st.dataframe(view.assign(status=view["status"].map(badge)), hide_index=True)
        st.caption(f"{len(view)} facts · ⚠️ rows come from the earlier relationship table and still need a verse.")

# ------------------------------------------------------------------ cautions
with tab_caution:
    st.markdown("#### Cautions shown with every answer about the herb")
    ca = q("MATCH (d:Dravya)-[:HAS_CAUTION]->(c:CautionClaim) "
           "RETURN d.name_iast AS herb, c.population AS population, c.caution AS caution, c.kind AS kind, "
           "c.citation AS citation, c.source_id AS source, c.verse_ref AS verse, c.status AS status ORDER BY herb")
    if ca.empty:
        st.info("No cautions in the graph yet. Add a `cautions` tab to the sheet and reload with "
                "`python pipeline/build_kb.py`; until then the app uses data/proposed/*cautions*.csv.")
    else:
        st.dataframe(ca.assign(status=ca["status"].map(badge)), hide_index=True)

# --------------------------------------------------------------------- graph
with tab_graph:
    st.markdown("#### Connections around one herb")
    g_pick = st.selectbox("Herb ", dravyas["id"].tolist(), format_func=lambda i: label_of[i], key="g")
    kinds = st.multiselect("Show", ["properties", "prescriptions", "names", "indications"],
                           default=["properties", "prescriptions"])
    edges = []
    if "properties" in kinds:
        df = q("MATCH (c:PropertyClaim)-[:OF_DRAVYA]->(d:Dravya {id:$id}), (c)-[:CLAIMS_VALUE]->(v) "
               "OPTIONAL MATCH (c)-[:STATED_IN]->(:Verse)-[:IN_TEXT]->(t:Text) "
               "RETURN DISTINCT d.name_iast AS a, c.property_type + ': ' + v.value AS b, "
               "collect(DISTINCT t.id) AS src", id=g_pick)
        edges += [(r.a, r.b, ", ".join(r.src), "#7fb069") for r in df.itertuples()]
    if "prescriptions" in kinds:
        df = q("MATCH (c:Prescription)-[:OF_DRAVYA]->(d:Dravya {id:$id}), (c)-[:HAS_KALPANA]->(k) "
               "OPTIONAL MATCH (c)-[:HAS_ANUPANA]->(an) "
               "RETURN DISTINCT d.name_iast AS a, 'kalpanā: ' + k.name AS b, an.name AS anupana", id=g_pick)
        for r in df.itertuples():
            edges.append((r.a, r.b, "prescription", "#e6aa68"))
            if r.anupana:
                edges.append((r.b, "anupāna: " + r.anupana, "with", "#e6aa68"))
    if "names" in kinds:
        df = q("MATCH (c:SynonymClaim)-[:OF_DRAVYA]->(d:Dravya {id:$id}), (c)-[:NAME]->(n) "
               "RETURN DISTINCT d.name_iast AS a, n.iast AS b", id=g_pick)
        edges += [(r.a, "name: " + r.b, "synonym", "#9db4c0") for r in df.itertuples()]
    if "indications" in kinds:
        df = q("MATCH (c:IndicationClaim)-[:OF_DRAVYA]->(d:Dravya {id:$id}), (c)-[:TREATS]->(x) "
               "OPTIONAL MATCH (x)-[:AFFECTS]->(f) "
               "RETURN DISTINCT d.name_iast AS a, x.name AS b, collect(DISTINCT f.name) AS facs", id=g_pick)
        for r in df.itertuples():
            edges.append((r.a, "treats: " + r.b, "treats", "#ca3c25"))
            edges += [("treats: " + r.b, "faculty: " + f, "affects", "#a26769") for f in r.facs]
    if not edges:
        st.info("Nothing to show.")
    else:
        from pyvis.network import Network
        net = Network(height="600px", width="100%", directed=True, bgcolor="#ffffff", font_color="#222222")
        for a, b, title, color in edges:
            net.add_node(a, label=a, color="#2e5e4e" if a == label_of[g_pick].split(" (")[0] else color)
            net.add_node(b, label=b, color=color)
            net.add_edge(a, b, title=title)
        net.repulsion(node_distance=160)
        st.components.v1.html(net.generate_html(notebook=False), height=620)
