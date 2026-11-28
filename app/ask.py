"""Pramāṇa — "Ask the texts" (the public page, hosted on the Hugging Face Space).

    streamlit run app/ask.py

Demo questions open their precomputed answers (data/cache/demo_answers.json, made on the HPC GPU).
Other questions run live with the backend in PRAMANA_LLM (mock / local / remote).
"""
import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from pramana import cache  # noqa: E402
from pramana.config import DISCLAIMER, get_settings  # noqa: E402
from pramana.textutil import iast_to_dev  # noqa: E402

st.set_page_config(page_title="Pramāṇa — Ask the texts", page_icon="📜", layout="wide")

STATUS_BADGE = {
    "accepted": "✅ expert-accepted", "edited": "✏️ expert-edited", "self_checked": "☑️ self-checked",
    "draft": "📝 draft, not yet reviewed", "uncertain": "❓ uncertain", "legacy_unsourced": "⚠️ no source",
    "text": "📖 text search hit (not reviewed)",
}
CREDITS = ("AyurParam (BharatGen) · Vaidyaratnam Ayurveda Research Institute (VARI) · SARIT · GRETIL · "
           "e-Nighantu (NIIMH, CCRAS) · NAMASTE (Ministry of Ayush) · WHO IST Ayurveda")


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


def badge(status: str) -> str:
    return STATUS_BADGE.get(status, status or "")


def show_answer(a, built_with: str = ""):
    if a.emergency:
        for w in a.warnings:
            st.error(f"**{w.title}.** {w.text}")
        return

    pop = [w for w in a.warnings if w.kind in ("population", "dose")]
    cau = [w for w in a.warnings if w.kind == "caution"]
    for w in a.warnings:
        if w.kind == "gap":
            st.info(f"**{w.title}.** {w.text}")
    if pop:
        st.warning("\n\n".join(f"**{w.title}.** {w.text}" for w in pop))
    if cau:
        with st.expander(f"⚠️ Cautions for this herb ({len(cau)})", expanded=bool(pop)):
            for w in cau:
                st.markdown(f"- **{w.title}** — {w.text}  \n  _Source: {w.source or 'to be added'}"
                            f"{' · ' + badge(w.status) if w.status else ''}_")

    st.subheader("Answer from the texts")
    if not a.verified:
        st.info("No sentence of the answer could be checked against the evidence.")
    for s in a.verified:
        cites = " ".join(f"`{c}`" for c in s.citations)
        label = "  \n  _Classical reference, not a prescription._" if s.dose_label else ""
        st.markdown(f"- {s.text} {cites}{label}")

    if a.unverified:
        with st.expander(f"Unverified ({len(a.unverified)}) — the verifier could not match these to the evidence"):
            for s in a.unverified:
                st.markdown(f"- {s.text} {' '.join(f'`{c}`' for c in s.citations)}  \n  _{s.reason}_")

    if a.evidence:
        st.subheader("Evidence")
        for e in a.evidence:
            with st.expander(f"{e.eid} · {e.source_name} — {e.ref} · {badge(e.status)}"):
                dev = e.text_dev or (iast_to_dev(e.text_iast) if e.text_iast else "")
                if dev:
                    st.markdown(f"<div style='font-size:1.15em'>{html.escape(dev)}</div>", unsafe_allow_html=True)
                if e.text_iast:
                    st.caption(e.text_iast)
                if e.translation:
                    st.markdown(f"**Meaning:** {e.translation}")
                if e.facts:
                    st.markdown("**Facts recorded:** " + "; ".join(e.facts))
                if e.terms:
                    st.markdown("**Terms (NAMASTE):** " + "; ".join(f"*{k}* = {v}" for k, v in e.terms.items()))
                if e.note:
                    st.caption(f"Note: {e.note}")

    if a.disagreements:
        st.subheader("Where the texts disagree")
        for d in a.disagreements:
            vals = " vs ".join(f"**{v}** ({', '.join(src)})" for v, src in d.values.items())
            st.markdown(f"- {d.property_type}: {vals}" + (f" — {d.note}" if d.note else ""))

    if a.plain_answer:
        with st.expander("Plain AyurParam (no retrieval, no checking) — for comparison"):
            st.write(a.plain_answer)

    st.info(a.disclaimer or DISCLAIMER)
    src = f"precomputed ({built_with or a.backend})" if a.from_cache else f"live ({a.backend})"
    st.caption(f"Answer {src} · verifier: {a.verify_mode} · time: {a.timings.get('total', 0):.1f}s")


# ------------------------------------------------------------------------------------------------ page
st.title("📜 Pramāṇa — Ask the texts")
st.markdown("Answers about **Guḍūcī (Giloy) as a Medhya Rasāyana**, written by **AyurParam** only from the "
            "classical texts, with a source for every sentence. English or Hindi; Sanskrit in IAST or Devanagari.")

meta, answers = cached()
s = get_settings()
with st.sidebar:
    st.header("Demo questions")
    for item in cache.demo_questions():
        if st.button(item["question"], key=item["id"], use_container_width=True):
            st.session_state["q"] = item["question"]
    st.divider()
    st.caption(f"Model backend: **{s.llm}**")
    if meta:
        st.caption(f"Demo answers built {meta.get('built_at', '?')} with {meta.get('llm', {}).get('backend', '?')}"
                   f" · {meta.get('status', '')}")
    else:
        st.caption("No precomputed answers yet (run `python -m pramana.cache build`).")

q = st.text_input("Your question", value=st.session_state.get("q", ""),
                  placeholder="e.g. Which form of Guḍūcī is used for memory?")
if q:
    hit = answers.get(cache.key(q))
    if hit:
        llm_meta = meta.get("llm", {})
        show_answer(hit, f"{llm_meta.get('backend', '?')} on {llm_meta.get('device', 'unknown device')}")
    else:
        if s.llm == "local":
            st.caption("Running AyurParam on this machine's CPU — this can take a few minutes.")
        llm = engine()
        from pramana.pipeline import answer
        with st.spinner("Searching the texts and writing the answer …"):
            show_answer(answer(q, llm=llm))

st.divider()
st.caption(f"Credits: {CREDITS}. Texts are downloaded at run time and not redistributed. "
           "Code: MIT licence.")
