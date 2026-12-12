"""Data objects passed between the pipeline steps and saved in the answer cache (JSON)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields


@dataclass
class Evidence:
    eid: str                     # "E1" …
    kind: str                    # "fact" (sheet / graph claims of one verse) | "verse" (text index)
    source_id: str
    source_name: str
    ref: str
    text_iast: str = ""
    text_dev: str = ""
    translation: str = ""        # English meaning from the sheet (reviewed or draft)
    facts: list[str] = field(default_factory=list)       # e.g. "rasa: tikta", "kalpana: svarasa"
    terms: dict[str, str] = field(default_factory=dict)  # Sanskrit term -> English meaning (NAMASTE/WHO)
    status: str = ""             # weakest review status of the claims in this item
    claim_ids: list[str] = field(default_factory=list)
    note: str = ""
    score: float = 0.0

    def english(self) -> str:
        """Everything a reader (or AyurParam) can use as English evidence."""
        facts = "; ".join(self.facts)
        return " ".join(p for p in [self.translation, f"Facts: {facts}." if facts else ""] if p)

    def all_text(self) -> str:
        terms = " ".join(f"{k} {v}" for k, v in self.terms.items())
        return " ".join([self.text_iast, self.text_dev, self.english(), terms, self.note])


@dataclass
class Sentence:
    text: str
    citations: list[str] = field(default_factory=list)
    verified: bool = False
    reason: str = ""
    dose_label: bool = False
    cited_by: str = ""        # model (AyurParam wrote the [E#]) | verifier (matched by word overlap) | "" none
    # for the reader (app): why the sentence passed or failed, in plain words; the evidence words that matched it
    # (highlighted in the source card); the sentence's own words that the source does not contain
    why: str = ""
    matched: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)
    # how much of it the source backs (12 Dec 2026): verified | partial (unverified, but a real part of its key words
    # is in the cited source and it adds no number, dose or claim) | unsupported. `overlap` is that share (0-1).
    # "partial" never counts as verified: the sentence stays in the unverified list.
    support: str = ""
    overlap: float = 0.0
    # Hindi questions (PRAMANA_HINDI=translate): `text_en` is the English sentence that was verified, `text` its
    # Hindi translation; when the translation fails its checks, `text` stays English and `translation_note` says why.
    text_en: str = ""
    translation_note: str = ""


@dataclass
class Warning:
    kind: str        # emergency | population | caution | dose
    title: str
    text: str
    source: str = ""
    status: str = ""
    group: str = ""  # population key in English (pregnancy, child …), whatever the display language


@dataclass
class Disagreement:
    property_type: str
    values: dict[str, list[str]]   # value -> source ids
    note: str = ""


@dataclass
class Answer:
    question: str
    language: str = "en"
    herb: str = ""
    herb_assumed: bool = False       # no herb named in the question: the answer is about Guḍūcī (D1)
    # what AyurParam was actually asked, when it differs from the question: a personal question ("can my mother take
    # it?") becomes "what do the texts say …" (the personal part is the safety layer's job), a Hindi question is put
    # in English. Shown in the app, so nothing is hidden.
    model_question: str = ""
    emergency: bool = False
    warnings: list[Warning] = field(default_factory=list)
    verified: list[Sentence] = field(default_factory=list)
    unverified: list[Sentence] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    disagreements: list[Disagreement] = field(default_factory=list)
    not_found: bool = False
    raw_answer: str = ""
    plain_answer: str = ""           # plain AyurParam, no retrieval (demo 6 / system A)
    disclaimer: str = ""
    backend: str = ""
    facts_backend: str = ""          # where the knowledge-base facts came from: neo4j | sheet
    verify_mode: str = ""
    hindi_mode: str = ""             # Hindi questions: translate (answer + verify in English, then translate) | direct
    timings: dict[str, float] = field(default_factory=dict)
    from_cache: bool = False
    # no language model answered (public server without a GPU, or the model is offline/busy): the answer is the
    # retrieved source passages and the safety warnings only, with no generated sentences
    evidence_only: bool = False
    notice: str = ""
    # 2,048-token budget (PLAN §3.4.4): prompt_tokens, limit, evidence_in / evidence_kept, dropped E-ids,
    # shortened (evidence text cut), exact (AyurParam's tokenizer, not an estimate), over_limit
    budget: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Answer":
        # unknown keys are dropped: a cache written by a newer or older version still loads (review, 10 Dec 2026)
        def only(kls, x: dict) -> dict:
            names = {f.name for f in fields(kls)}
            return {k: v for k, v in x.items() if k in names}
        d = only(cls, d)
        d["warnings"] = [Warning(**only(Warning, w)) for w in d.get("warnings", [])]
        d["verified"] = [Sentence(**only(Sentence, s)) for s in d.get("verified", [])]
        d["unverified"] = [Sentence(**only(Sentence, s)) for s in d.get("unverified", [])]
        d["evidence"] = [Evidence(**only(Evidence, e)) for e in d.get("evidence", [])]
        d["disagreements"] = [Disagreement(**only(Disagreement, x)) for x in d.get("disagreements", [])]
        return cls(**d)
