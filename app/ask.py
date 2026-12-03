"""Pramāṇa — "Ask the texts" (the public page, hosted on the Hugging Face Space).

    streamlit run app/ask.py

Demo questions open their precomputed answers (data/cache/demo_answers.json, made on the HPC GPU).
Other questions run live with the backend in PRAMANA_LLM (mock / local / remote).

Layout (PLAN §3.2): warnings → verified answer with citations → unverified (collapsed) → evidence → where the texts
disagree → disclaimer → credits. All text shown comes from the Answer object; nothing here adds Ayurveda content.
"""
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from pramana import cache  # noqa: E402
from pramana.config import DISCLAIMER, get_settings  # noqa: E402
from pramana.textutil import iast_to_dev  # noqa: E402

st.set_page_config(page_title="Pramāṇa · Ask the texts", page_icon="📜", layout="centered",
                   initial_sidebar_state="collapsed")

# review status -> (label, css class); weakest status of the claims behind each item
STATUS = {
    "accepted": ("Expert-accepted", "ok"), "edited": ("Expert-edited", "ok"),
    "self_checked": ("Self-checked", "mid"), "draft": ("Draft · not yet reviewed", "mid"),
    "uncertain": ("Uncertain", "low"), "legacy_unsourced": ("No source", "low"),
    "text": ("Text search hit · not reviewed", "plain"),
}
CREDITS = ["AyurParam (BharatGen)", "Vaidyaratnam Ayurveda Research Institute (VARI)", "SARIT", "GRETIL",
           "e-Nighantu (NIIMH, CCRAS)", "NAMASTE (Ministry of Ayush)", "WHO IST Ayurveda"]
STEPS = [("Safety", "red flags & who is asking"), ("Names", "Giloy · अमृता · amṛtā → Guḍūcī"),
         ("Search", "verses + knowledge graph"), ("AyurParam", "writes from evidence only"),
         ("Verify", "every sentence vs its source")]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,500;0,8..60,600;0,8..60,700;1,8..60,400&family=Tiro+Devanagari+Sanskrit&family=Inter:wght@500;600&display=swap');
:root{--ink:#2A2118;--muted:#76685A;--paper:#FBF7EF;--card:#FFFDF8;--line:#E7DCC8;--saffron:#B4561B;
--saffron-soft:#F6E3D3;--leaf:#2F6B4F;--leaf-soft:#E1EFE6;--amber:#9A6A00;--amber-soft:#FBF0D3;--rose:#A23B2C;
--rose-soft:#F8E1DC;--slate:#5B6470;--slate-soft:#ECEEF1}
html,body,.stMarkdown,p,li,input{font-family:'Source Serif 4',Georgia,serif}
[data-testid="stIconMaterial"],span[class*="material"]{font-family:'Material Symbols Rounded'!important}
.block-container{padding-top:2.2rem;max-width:860px}
header[data-testid="stHeader"]{background:transparent}
#MainMenu,footer{visibility:hidden}
.dev{font-family:'Tiro Devanagari Sanskrit',serif}
.sans{font-family:'Inter',system-ui,sans-serif}

.hero{text-align:center;padding:.4rem 0 1.2rem}
.hero .mark{font-family:'Tiro Devanagari Sanskrit',serif;font-size:1.25rem;color:var(--saffron);letter-spacing:.06em}
.hero h1{font-family:'Source Serif 4',Georgia,serif;font-weight:650;font-size:3rem;line-height:1.05;margin:.1rem 0 .35rem;color:var(--ink);padding:0}
.hero p{color:var(--muted);font-size:1.08rem;max-width:620px;margin:0 auto}
.hero p b{color:var(--ink);font-weight:600}
.rule{height:1px;background:linear-gradient(90deg,transparent,var(--line),transparent);margin:1.1rem 0}

.steps{display:flex;gap:.4rem;justify-content:center;flex-wrap:wrap;margin:.2rem 0 1.4rem}
.step{display:flex;align-items:center;gap:.45rem;background:var(--card);border:1px solid var(--line);border-radius:999px;padding:.28rem .75rem .28rem .3rem;font-family:'Inter',sans-serif;font-size:.74rem;color:var(--muted)}
.step i{font-style:normal;display:inline-grid;place-items:center;width:1.3rem;height:1.3rem;border-radius:50%;background:var(--saffron-soft);color:var(--saffron);font-weight:600;font-size:.7rem}
.step b{color:var(--ink);font-weight:600}

.label{font-family:'Inter',sans-serif;font-size:.72rem;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);margin:.2rem 0 .5rem}
div[data-testid="stForm"]{border:1px solid var(--line);background:var(--card);border-radius:16px;padding:1rem 1.1rem .4rem;box-shadow:0 1px 0 rgba(42,33,24,.03),0 8px 24px -16px rgba(42,33,24,.25)}
div[data-testid="stForm"] input{font-size:1.06rem}
.stButton>button,.stFormSubmitButton>button{border-radius:999px;font-family:'Inter',sans-serif;font-weight:500}
div[data-testid="stHorizontalBlock"] .stButton>button{min-height:3.4rem;text-align:left;justify-content:flex-start;background:var(--card);border:1px solid var(--line);color:var(--ink);font-size:.86rem;line-height:1.3;border-radius:14px;white-space:normal}
div[data-testid="stHorizontalBlock"] .stButton>button div,div[data-testid="stHorizontalBlock"] .stButton>button p{white-space:normal;text-align:left;justify-content:flex-start;overflow:visible;text-overflow:clip;width:100%}
div[data-testid="stHorizontalBlock"] .stButton>button:hover{border-color:var(--saffron);color:var(--saffron);background:#FFF8F1}

.qhead{margin:1.6rem 0 .8rem}
.qhead .q{font-family:'Source Serif 4',Georgia,serif;font-size:1.55rem;line-height:1.25;color:var(--ink);font-weight:500}
.meta{display:flex;flex-wrap:wrap;gap:.4rem;margin-top:.6rem}
.chip{font-family:'Inter',sans-serif;font-size:.72rem;font-weight:500;padding:.18rem .6rem;border-radius:999px;border:1px solid var(--line);background:var(--card);color:var(--muted);white-space:nowrap}
.chip.ok{background:var(--leaf-soft);border-color:#C5DFCF;color:var(--leaf)}
.chip.mid{background:var(--amber-soft);border-color:#EED9A3;color:var(--amber)}
.chip.low{background:var(--rose-soft);border-color:#EDC3BA;color:var(--rose)}
.chip.plain{background:var(--slate-soft);border-color:#D8DCE2;color:var(--slate)}

.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:.55rem;margin:.9rem 0 1.1rem}
.stat{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:.6rem .75rem}
.stat .n{font-family:'Source Serif 4',Georgia,serif;font-size:1.5rem;line-height:1;color:var(--ink)}
.stat .n small{font-size:.85rem;color:var(--muted)}
.stat .t{font-family:'Inter',sans-serif;font-size:.7rem;color:var(--muted);margin-top:.3rem;text-transform:uppercase;letter-spacing:.06em}
.bar{height:4px;border-radius:4px;background:var(--line);margin-top:.45rem;overflow:hidden}
.bar span{display:block;height:100%;background:var(--leaf)}

.alert{border-radius:14px;padding:.85rem 1rem;margin:.55rem 0;border:1px solid;display:flex;gap:.75rem}
.alert .ico{font-size:1.1rem;line-height:1.4}
.alert h4{font-family:'Inter',sans-serif;font-size:.86rem;font-weight:600;margin:0 0 .15rem;padding:0}
.alert p{margin:.1rem 0;font-size:.97rem}
.alert ul{margin:.2rem 0 0;padding-left:1.1rem}
.alert li{margin:.25rem 0}
.alert .src{font-size:.8rem;color:var(--muted);font-style:italic}
.alert.danger{background:var(--rose-soft);border-color:#E7B4A9;color:#5E1E14}
.alert.warn{background:var(--amber-soft);border-color:#EBD08E;color:#4D3A07}
.alert.info{background:var(--slate-soft);border-color:#D3D8DF;color:#2C333C}

.answer{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--leaf);border-radius:14px;padding:1.05rem 1.2rem;margin:.4rem 0 .8rem}
.answer .hd{display:flex;align-items:center;justify-content:space-between;margin-bottom:.5rem}
.answer .hd span{font-family:'Inter',sans-serif;font-size:.74rem;font-weight:600;color:var(--leaf);letter-spacing:.06em;text-transform:uppercase}
.sent{font-size:1.04rem;line-height:1.65;margin:.5rem 0;color:var(--ink)}
.sent .dose{display:block;font-size:.8rem;color:var(--amber);font-style:italic}
.cite{display:inline-block;font-family:'Inter',sans-serif;font-size:.68rem;font-weight:600;color:var(--saffron);background:var(--saffron-soft);border-radius:6px;padding:.05rem .38rem;margin-left:.2rem;vertical-align:.12em;cursor:help;text-decoration:none}
.unv .sent{color:var(--muted)}
.unv .why{display:block;font-size:.8rem;font-style:italic;color:var(--rose)}
.empty{color:var(--muted);font-style:italic}

.ev{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:1rem 1.15rem;margin:.65rem 0}
.ev .top{display:flex;gap:.7rem;align-items:flex-start;justify-content:space-between;flex-wrap:wrap}
.ev .id{font-family:'Inter',sans-serif;font-weight:600;font-size:.78rem;color:#fff;background:var(--saffron);border-radius:8px;padding:.15rem .5rem;margin-right:.55rem}
.ev .src{font-family:'Source Serif 4',Georgia,serif;font-size:1.08rem;color:var(--ink)}
.ev .ref{color:var(--muted);font-size:.92rem}
.verse{margin:.75rem 0 .3rem;padding:.75rem .95rem;background:#FAF3E6;border-radius:10px;border:1px dashed #E2CFAE;max-height:17rem;overflow-y:auto;overflow-wrap:anywhere}
.ev .top .chip{flex-shrink:0}
.verse .dev{font-size:1.22rem;line-height:1.75;color:#3B2A17}
.verse .iast{font-style:italic;color:var(--muted);font-size:.93rem;margin-top:.35rem;line-height:1.55}
.ev .mean{margin:.55rem 0 .2rem;font-size:.98rem}
.ev .mean b,.ev .sub{font-family:'Inter',sans-serif;font-size:.7rem;letter-spacing:.07em;text-transform:uppercase;color:var(--muted);font-weight:600}
.facts{display:flex;flex-wrap:wrap;gap:.3rem;margin:.35rem 0}
.fact{font-family:'Inter',sans-serif;font-size:.74rem;background:var(--leaf-soft);color:var(--leaf);border-radius:6px;padding:.12rem .45rem}
.terms{margin:.35rem 0 0;font-size:.92rem}
.terms div{margin:.12rem 0}
.terms i{color:var(--saffron)}
.note{font-size:.84rem;color:var(--muted);border-top:1px solid var(--line);margin-top:.6rem;padding-top:.45rem}

.dis{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:.85rem 1.05rem;margin:.55rem 0}
.dis .pt{font-family:'Inter',sans-serif;font-size:.74rem;text-transform:uppercase;letter-spacing:.08em;color:var(--muted);font-weight:600}
.dis .vs{display:flex;align-items:stretch;gap:.5rem;margin-top:.45rem;flex-wrap:wrap}
.dis .side{flex:1;min-width:140px;background:#FAF3E6;border-radius:10px;padding:.5rem .7rem}
.dis .side b{font-family:'Source Serif 4',Georgia,serif;font-size:1.15rem;display:block}
.dis .side span{font-size:.82rem;color:var(--muted)}
.dis .or{align-self:center;font-family:'Inter',sans-serif;font-size:.72rem;color:var(--muted)}

.plain{background:var(--slate-soft);border-radius:12px;padding:.9rem 1rem;color:#2C333C;font-size:.98rem;line-height:1.6}
.disc{text-align:center;font-size:.95rem;color:var(--ink);background:var(--saffron-soft);border-radius:12px;padding:.7rem 1rem;margin:1.2rem 0 .4rem}
.foot{text-align:center;font-family:'Inter',sans-serif;font-size:.72rem;color:var(--muted);line-height:1.7;margin-top:1.4rem}
.foot b{color:var(--ink);font-weight:600}
div[data-baseweb="tab-list"]{gap:.25rem}
button[data-baseweb="tab"]{font-family:'Inter',sans-serif}
@media (max-width:640px){.hero h1{font-size:2.3rem}.stats{grid-template-columns:repeat(2,1fr)}.step span.d{display:none}}
</style>
"""


# ------------------------------------------------------------------------------------------------ data
@st.cache_resource(show_spinner="Loading the texts and the model …")
def engine():
    import os

    from pramana import index, llm
    if os.environ.get("PRAMANA_FETCH_TEXTS") == "1" and not index.INDEX_FILE.exists():
        # Hugging Face Space: texts are downloaded at start-up, never stored in the repo (licences)
        from pipeline.paryaya import sources
        sources.ensure()
        index.build(verbose=False)
    index.get_index()
    return llm.get_llm()


@st.cache_data
def cached():
    return cache.load()


# ------------------------------------------------------------------------------------------------ html bits
def html(s: str):
    st.markdown(s, unsafe_allow_html=True)


def chip(status: str) -> str:
    label, cls = STATUS.get(status, (status or "", "plain"))
    return f'<span class="chip {cls}">{escape(label)}</span>' if label else ""


def cite(eid: str, ev: dict) -> str:
    e = ev.get(eid)
    tip = f"{e.source_name} · {e.ref}" if e else "citation not in the evidence list"
    return f'<span class="cite" title="{escape(tip)}">{escape(eid)}</span>'


def alert(kind: str, icon: str, title: str, body: str) -> str:
    return (f'<div class="alert {kind}"><div class="ico">{icon}</div><div><h4>{escape(title)}</h4>{body}</div>'
            f'</div>')


def weakest(a) -> str:
    order = ["legacy_unsourced", "uncertain", "text", "draft", "self_checked", "edited", "accepted"]
    seen = [e.status for e in a.evidence if e.status in order]
    return min(seen, key=order.index) if seen else ""


# ------------------------------------------------------------------------------------------------ sections
def show_warnings(a):
    gaps = [w for w in a.warnings if w.kind == "gap"]
    pop = [w for w in a.warnings if w.kind in ("population", "dose")]
    cau = [w for w in a.warnings if w.kind == "caution"]
    if pop:
        body = "<ul>" + "".join(f"<li><b>{escape(w.title)}.</b> {escape(w.text)}</li>" for w in pop) + "</ul>"
        html(alert("warn", "⚠️", "Please read before the answer", body))
    for w in gaps:
        html(alert("info", "ℹ️", w.title, f"<p>{escape(w.text)}</p>"))
    if cau:
        with st.expander(f"Cautions recorded for this herb ({len(cau)})", expanded=bool(pop), icon="🛡️"):
            for w in cau:
                src = escape(w.source or "source to be added")
                html(f'<div class="alert warn" style="margin:.35rem 0"><div><h4>{escape(w.title)} {chip(w.status)}'
                     f'</h4><p>{escape(w.text)}</p><span class="src">Source: {src}</span></div></div>')


def show_stats(a):
    total = len(a.verified) + len(a.unverified)
    pct = int(100 * len(a.verified) / total) if total else 0
    sources = len({e.source_id for e in a.evidence})
    secs = a.timings.get("total", 0)
    html(f"""<div class="stats">
<div class="stat"><div class="n">{len(a.verified)}<small>/{total}</small></div><div class="t">sentences verified</div><div class="bar"><span style="width:{pct}%"></span></div></div>
<div class="stat"><div class="n">{len(a.evidence)}</div><div class="t">evidence passages</div></div>
<div class="stat"><div class="n">{sources}</div><div class="t">classical sources</div></div>
<div class="stat"><div class="n">{secs:.1f}<small>s</small></div><div class="t">{'precomputed' if a.from_cache else 'answer time'}</div></div>
</div>""")


def show_answer_tab(a, ev):
    if a.verified:
        rows = []
        for s in a.verified:
            dose = '<span class="dose">Classical reference, not a prescription.</span>' if s.dose_label else ""
            rows.append(f'<p class="sent">{escape(s.text)}{"".join(cite(c, ev) for c in s.citations)}{dose}</p>')
        html(f'<div class="answer"><div class="hd"><span>✓ Verified against the sources</span></div>'
             f'{"".join(rows)}</div>')
    else:
        html(alert("info", "ℹ️", "Nothing could be verified",
                   "<p>No sentence of the answer could be checked against the evidence.</p>"))
    if a.unverified:
        with st.expander(f"Unverified ({len(a.unverified)}): the verifier could not match these to the evidence",
                         icon="⚠️"):
            rows = [f'<p class="sent">{escape(s.text)}{"".join(cite(c, ev) for c in s.citations)}'
                    f'<span class="why">{escape(s.reason)}</span></p>' for s in a.unverified]
            html(f'<div class="unv">{"".join(rows)}</div>')


def show_evidence_tab(a):
    if not a.evidence:
        html('<p class="empty">No passage in the texts matched this question.</p>')
        return
    for e in a.evidence:
        dev = e.text_dev or (iast_to_dev(e.text_iast) if e.text_iast else "")
        verse = ""
        if dev or e.text_iast:
            verse = ('<div class="verse">' + (f'<div class="dev" lang="sa">{escape(dev)}</div>' if dev else "")
                     + (f'<div class="iast">{escape(e.text_iast)}</div>' if e.text_iast else "") + "</div>")
        parts = [f'<div class="ev"><div class="top"><div><span class="id">{escape(e.eid)}</span>'
                 f'<span class="src">{escape(e.source_name)}</span> <span class="ref">· {escape(e.ref)}</span></div>'
                 f'{chip(e.status)}</div>{verse}']
        if e.translation:
            parts.append(f'<div class="mean"><b>Meaning</b><br>{escape(e.translation)}</div>')
        if e.facts:
            facts = [f for x in e.facts for f in x.split("; ") if f]
            parts.append('<div class="sub" style="margin-top:.55rem">Facts recorded</div><div class="facts">'
                         + "".join(f'<span class="fact">{escape(f)}</span>' for f in facts) + "</div>")
        if e.terms:
            parts.append('<div class="sub" style="margin-top:.55rem">Terms (NAMASTE / WHO)</div><div class="terms">'
                         + "".join(f"<div><i>{escape(k)}</i> — {escape(v)}</div>" for k, v in e.terms.items())
                         + "</div>")
        if e.note:
            parts.append(f'<div class="note">Note: {escape(e.note)}</div>')
        parts.append("</div>")
        html("".join(parts))


def show_disagreements_tab(a):
    if not a.disagreements:
        html('<p class="empty">The evidence found shows no opposite values between texts.</p>')
        return
    for d in a.disagreements:
        sides = '<span class="or">vs</span>'.join(
            f'<div class="side"><b>{escape(v)}</b><span>{escape(", ".join(src))}</span></div>'
            for v, src in d.values.items())
        note = f'<div class="note">{escape(d.note)}</div>' if d.note else ""
        html(f'<div class="dis"><div class="pt">{escape(d.property_type)}</div><div class="vs">{sides}</div>'
             f'{note}</div>')


def show_answer(a, built_with: str = ""):
    ev = {e.eid: e for e in a.evidence}
    src = f"Precomputed · {built_with or a.backend}" if a.from_cache else f"Live · {a.backend}"
    lang = ' lang="hi"' if a.language == "hi" else ""
    meta = [f'<span class="chip">{escape(src)}</span>', f'<span class="chip">Verifier: {escape(a.verify_mode)}</span>']
    if a.evidence and weakest(a):
        meta.append(chip(weakest(a)))
    html(f'<div class="qhead"><div class="q"{lang}>{escape(a.question)}</div><div class="meta">{"".join(meta)}'
         f'</div></div>')

    if a.emergency:
        body = "".join(f"<p><b>{escape(w.title)}.</b> {escape(w.text)}</p>" for w in a.warnings)
        html(alert("danger", "🚨", "This needs urgent medical care", body))
        return

    show_warnings(a)
    show_stats(a)

    tabs = ["Answer", f"Evidence ({len(a.evidence)})", f"Where texts disagree ({len(a.disagreements)})"]
    if a.plain_answer:
        tabs.append("Compare: plain AyurParam")
    t = st.tabs(tabs)
    with t[0]:
        show_answer_tab(a, ev)
    with t[1]:
        show_evidence_tab(a)
    with t[2]:
        show_disagreements_tab(a)
    if a.plain_answer:
        with t[3]:
            html('<p class="empty" style="font-style:normal">The same model without retrieval or checking, '
                 'for comparison. No citations, not verified.</p>')
            html(f'<div class="plain">{escape(a.plain_answer)}</div>')

    html(f'<div class="disc">{escape(a.disclaimer or DISCLAIMER)}</div>')


# ------------------------------------------------------------------------------------------------ page
html(CSS)
meta, answers = cached()
s = get_settings()
demos = cache.demo_questions()

# ?q=… opens a question directly (shareable links for the jury and the team)
_shared = st.query_params.get("q", "")
st.session_state.setdefault("q_input", _shared)
st.session_state.setdefault("ask", _shared)


def pick(question: str):
    st.session_state.q_input = question
    st.session_state.ask = question


html("""<div class="hero"><div class="mark">प्रमाण</div><h1>Pramāṇa</h1>
<p>Ask the classical texts about <b>Guḍūcī (Giloy) as a Medhya Rasāyana</b>. AyurParam writes every answer only
from the verses it finds, cites a source for each sentence, and a verifier checks it.</p></div>""")
html('<div class="steps">' + "".join(
    f'<div class="step"><i>{n}</i><b>{escape(t)}</b><span class="d">{escape(d)}</span></div>'
    for n, (t, d) in enumerate(STEPS, 1)) + "</div>")

with st.form("ask_form", clear_on_submit=False, border=False):
    st.text_input("Your question", key="q_input", label_visibility="collapsed",
                  placeholder="Ask in English or Hindi, e.g. Which form of Guḍūcī is used for memory?")
    c1, c2 = st.columns([5, 1.3])
    c1.caption("Sanskrit terms in IAST or Devanagari. Demo questions open instantly.")
    if c2.form_submit_button("Ask the texts", type="primary", use_container_width=True):
        st.session_state.ask = st.session_state.q_input

html('<div class="label" style="margin-top:1rem">Try a demo question</div>')
cols = st.columns(2)
for i, item in enumerate(demos):
    cols[i % 2].button(item["question"], key=item["id"], on_click=pick, args=(item["question"],),
                       use_container_width=True)

q = st.session_state.ask.strip()
if q:
    st.query_params["q"] = q
    hit = answers.get(cache.key(q))
    if hit:
        llm_meta = meta.get("llm", {})
        show_answer(hit, f"{llm_meta.get('backend', '?')} on {llm_meta.get('device', 'unknown device')}")
    else:
        llm = engine()
        from pramana.pipeline import answer
        note = " AyurParam is running on CPU here, so this can take a few minutes." if s.llm == "local" else ""
        with st.spinner(f"Searching the texts and writing the answer …{note}"):
            res = answer(q, llm=llm)
        show_answer(res)

with st.sidebar:
    st.markdown("### About this answer engine")
    st.caption(f"Model backend: **{s.llm}**")
    if meta:
        st.caption(f"Demo answers built {meta.get('built_at', '?')} with "
                   f"{meta.get('llm', {}).get('backend', '?')} · {meta.get('status', '')}")
    else:
        st.caption("No precomputed answers yet (run `python -m pramana.cache build`).")
    st.markdown("**Review badges**")
    for k, (label, cls) in STATUS.items():
        html(f'<div style="margin:.2rem 0"><span class="chip {cls}">{escape(label)}</span></div>')

html('<div class="rule"></div><div class="foot"><b>Credits</b><br>' + " · ".join(escape(c) for c in CREDITS)
     + "<br>Texts are downloaded at run time and not redistributed · Code under the MIT licence</div>")
