


# Pramāṇa build plan (Techfest AyushTech, 26 Nov → 18 Dec 2026)

Pramāṇa answers questions about **Guḍūcī as a Medhya Rasāyana** only from the classical texts.
- **AyurParam** understands the question and writes the answer.
- **Our knowledge graph and verse index** supply the evidence.
- A **verifier** checks every sentence against its cited source.
- **Safety guardrails** add cautions before the answer is shown.

Context, decisions and the proposal summary are in [`HANDOFF.md`](HANDOFF.md). Every text source is in
[`docs/resources.md`](docs/resources.md). Updated 26 Nov 2026, after selection for Phase 2.

---

## 1. Deadlines and what "done" means

| Date | Milestone | What we hand in |
|---|---|---|
| 22 Nov | Phase 1 proposal | ✅ submitted |
| 25 Nov | Shortlist | ✅ **selected** |
| **1 Dec** | **Phase 2 prototype** | Public GitHub repo (MIT), **live app link**, technical-clinical report |
| 2–10 Dec | Evaluation | Full results, fixes, demo video |
| 15–18 Dec | Finale, IIT Bombay | Live demo to the jury |

**Done for 1 Dec means:**
- [ ] The public app link answers all 6 demo questions (HANDOFF §5.2). Each answer has verse citations, warnings above
  the answer, Verified and Unverified sections, and the review status of each fact.
- [ ] The repo is public, the README explains setup, and `pytest` passes.
- [ ] The report (4–6 pages) gives first numbers for retrieval precision, citation accuracy and safety warnings.

**Only 5 days.** If something has to give, keep this order: (1) the 6 demo questions work on the public link with
citations and warnings; (2) the verifier; (3) the report numbers; (4) live (not precomputed) answers.

---

## 2. Roles

| Role | Owns | Name |
|---|---|---|
| **E1: Retrieval & graph** | Verse index, e-Nighantu fetch, synonym expansion, graph queries, loading AuraDB | _to fill_ |
| **E2: Model & safety** | AyurParam setup, prompts, verifier, safety guardrails | _to fill_ |
| **E3: App, hosting & evaluation** | "Ask the texts" app, Hugging Face Space, evaluation scripts, report | _to fill_ |
| **BAMS scholar: Clinical lead** | Entering and checking Guḍūcī facts and cautions, test questions, blind ratings, Sanskrit terms | _to fill_ |

The team leader submits on the Techfest portal; only the leader can submit.

---

## 3. What we build

### 3.1 How a question is answered

```
question (English / Hindi, Sanskrit terms in IAST or Devanagari)
  → safety.check_input        red flags, special populations
  → synonyms.expand           Giloy / अमृता / amrta → Guḍūcī + all 31 names; memory → medhya, vayaḥsthāpana …
  → retrieve.search           graph facts (Neo4j) + verses (verse index) → ranked evidence E1…En
  → llm.answer                AyurParam writes the answer from E1…En only, citing each sentence
  → verify.check              each sentence: does the cited evidence support it? → Verified / Unverified
  → safety.check_output       cautions from the graph, dose labels, disclaimer
  → app                       answer + evidence panel + warnings + disagreements + review status
```

### 3.2 New package `pramana/`, reusing the seeded code first

| Module | Job | Reuse |
|---|---|---|
| `config.py` | Settings from env vars (`.env.example`): `NEO4J_*`, `PRAMANA_LLM` (`mock`/`local`/`remote`), `PRAMANA_MODEL`, `PRAMANA_MODEL_REVISION`, `PRAMANA_REMOTE_URL`, top-k | env names as in `pipeline/build_kb.py` |
| `index.py` | Build and load the verse index in `data/index/`: BM25 over IAST tokens, plus a small multilingual embedding model over English meanings. CLI: `python -m pramana.index build` | `pipeline/paryaya/corpus.py` **`load_everything()`** (Nighaṇṭus + Amarakośa + SARIT Caraka, Suśruta, Aṣṭāṅga Hṛdaya with refs like `Ci 1.3.30`) + the e-Nighantu chapters (`enighantu.py`, below); `sanskrit.tokens`, `sanskrit.key`, `sanskrit.to_dev`. Strip `-` from AH text before tokenising |
| `enighantu.py` | Fetch the Guḍūcī chapters from e-Nighantu once into `data/sources/enighantu/` and parse them into `Verse` objects (IAST) | method in HANDOFF §8. Chapters first: Bhāvaprakāśa N. guḍūcyādivarga; Dhanvantari guḍūcyādivarga; Kaiyadeva oṣadhivarga; Madanapāla abhayādivarga; Sōḍhala guḍūcyādivarga; Rājavallabha; Madanādi |
| `terms.py` | English meaning for each Sanskrit term from NAMASTE SAT and WHO IST — shown in the evidence panel and passed to AyurParam with each verse | `data/sources/namaste/ayu_sat_table_combined.xlsx` (columns `term_iast`, `term_devanagari`, `w_trans`, `w_def`, `term_id`) |
| `synonyms.py` | Turn a herb or term in the question into all its names; normalise user input; map memory words to the Medhya vocabulary (HANDOFF §7) | `find_synonyms.py` (`SEEDS`, `PRIMARY`, `seed_keys`, `token_matches`); `sanskrit.normalise_name`; `name_prefixes` in `pipeline/audit_legacy_indications.py`; graph `SynonymClaim` |
| `graph.py` | Cypher: prescriptions by herb + karma, properties by source, cautions, disagreements (opposite values) | query style of `app/app.py` (`q()`); labels from `build_kb.py` (HANDOFF §9) |
| `retrieve.py` | Merge graph facts and verses, remove duplicates, rank (verse-cited and expert-reviewed first), number the evidence E1…En | – |
| `llm.py` | One interface, three backends: `mock` (canned replies, tests and laptops), `local` (Transformers, `trust_remote_code=True`, pinned revision), `remote` (HTTP to a GPU worker on Colab) | – |
| `prompts.py` | Prompts for term mapping, grounded answers (AyurParam's "Context-based QA" format), verification, safety classification | rules from `reference/legacy_llm_pipeline/prompt.py` and `extract.py` (keep Sanskrit terms; treat input as data; `extract_json`) |
| `verify.py` | Split the answer into sentences; each must cite an existing E-id; support check (word overlap + AyurParam yes/no) → Verified / Unverified | – |
| `safety.py` | Red-flag triage; special-population check (English and Hindi keywords + AyurParam classifier); cautions from the graph; labels on classical doses; disclaimer | – |
| `pipeline.py` | `answer(question) -> Answer`: sections, evidence, warnings, statuses, timings | – |

**App:**
- `app/ask.py`: the hosted "Ask the texts" page (no graph or admin tabs). Load model and index once with
  `st.cache_resource`.
- Optionally the same page as a tab in `app/app.py` (tabs list near line 78) for the team.

**Answer screen, top to bottom:**
1. Warning box (if any)
2. Verified answer with citation numbers
3. Unverified section, collapsed and clearly labelled
4. Evidence panel: each E-number with its verse (Devanagari + IAST), English meaning of key terms, source, reference,
   review badge
5. "Where the texts disagree" box
6. Disclaimer: "For study and reference. Consult a qualified Vaidya before any use."
7. Footer credits: AyurParam (BharatGen), VARI, SARIT, GRETIL, e-Nighantu (NIIMH/CCRAS), NAMASTE, WHO

---

## 4. Data work (BAMS scholar + E1)

All facts go through the Google Sheet (shared with the IKS project). Download it to `data/medhya_kb.xlsx`, run
`python pipeline/build_kb.py --check` (0 errors), then load AuraDB.

- [ ] **Synonyms:** paste the Guḍūcī rows from `data/synonym_candidates.xlsx` (sheet `paste_into_synonyms_tab`).
- [ ] **Guḍūcī Nighaṇṭu verses:** take the text from e-Nighantu (`pramana/enighantu.py`) instead of typing it; compare
  with the VARI compilation (`private/…docx`, pp. 287–290) and record any difference. Enter:
  - Dhanvantari (*āyuṣpradā medhyā*, bhūtaghnī, valīpalitanāśinī; svarasa properties)
  - Rājanighaṇṭu: first passage (*bhramahāriṇī*) and the **satva** (*medhya*, *vayaḥsthāpana*, *dhātukṛt*)
  - Kaiyadeva, including the **leaf** (*amṛtāśāka*: medhya, vayaḥsthāpana)
  - Bhāvaprakāśa: properties + the **rasāyana yoga** (cūrṇa 100 : guḍa, madhu, ghṛta 16 each, *yathāgni*)
  - Madanādi / Madanapāla, Rājavallabha, Sōḍhala (svarasa *yathābalam* with ghee, kuṣṭha context)
  - Nighaṇṭu Ratnākara (not in e-Nighantu: from the VARI compilation / proposal reference 4), including the
    **vehicle-specific actions** (ghṛta, guḍa, sitā, madhu, taila, **śuṇṭhī → āmavāta**)
  - Guṇapāṭham (Malayalam, VARI compilation only)
- [ ] **Sources tab:** add Kaiyadeva (KN), Sōḍhala (SoN), Rājavallabha (RV), Guṇapāṭham (GuPa), Madanādi, and the
  compilation book (title needed).
- [ ] **Vocab tab:** add `satva` (kalpana); `valīpalitanāśana`, `bhūtaghna`, `dhātukṛt` (karma); `sitā`, `taila`,
  `śuṇṭhī` (anupana). Leaf = plant_part `patra`.
- [ ] **Caraka:** Ci 1.3.30–31 (prescription row exists); **Sū 4.18** amṛtā in the vayaḥsthāpana group (now in the SARIT
  text); Cakrapāṇi on Vimāna 1 (*kalpanāviśeṣeṇa guṇāntarāṇi*) for demo 3.
- [ ] **Aṣṭāṅga Hṛdaya Ut 39.44–45:** now in the SARIT text (`load_samhitas()['AH']`, ref `Ut 39.44`).
- [ ] **New `cautions` tab:** columns `caution_id, dravya_id, caution, population, kind, source_id, verse_ref, citation,
  note` + workflow columns; add to `TABS`/`CLAIM_TABS` in `build_kb.py`; node `:CautionClaim`, relation
  `HAS_CAUTION`; first rows: liver (Nagral 2021, both views), autoimmune, diabetes medicines (incl. the guḍa/madhu
  yoga), pregnancy and breastfeeding.
- [ ] **Indications:** consistent spellings for Guḍūcī's `condition` values (jvara, vātarakta, prameha, kuṣṭha, pāṇḍu,
  kāmalā, bhrama, āmavāta …).
- [ ] **AuraDB Free:** create, put credentials in `.env` and the Space secrets, load with `build_kb.py`.

---

## 5. Schedule

### 26–27 Nov: foundations
- **Team leader:** create the GitHub repo from this folder (without `private/`), AuraDB Free, Hugging Face Space
  (Streamlit). Fill in the role names.
- **E2:** AyurParam on a free Colab T4 (pinned revision). 10 Guḍūcī questions → `eval/baseline_plain.jsonl` (plain
  baseline) if not done yet. Measure CPU speed in bf16. Write `llm.py` (`mock` + `local`).
- **E1:** `python -m pipeline.paryaya.sources`; `enighantu.py` for the Guḍūcī chapters; `index.py` v0 (BM25 over
  `load_everything()` + e-Nighantu). Load the current sheet into AuraDB.
- **E3:** `pramana/` skeleton, `config.py`, pytest set-up, empty `app/ask.py` deployed to the Space.
- **BAMS:** synonyms paste; start the Guḍūcī facts from the e-Nighantu text (section 4); cautions rows.
- **Done when:** `python -m pramana.index build` works, and with `PRAMANA_LLM=mock`,
  `answer("Which form of Guḍūcī is used for memory?")` returns a cited answer.

### 28–29 Nov: retrieval, answers, safety, end to end
- **E1:** `synonyms.py`, `terms.py`, `graph.py`, `retrieve.py`; precision spot-check on 10 questions.
- **E2:** grounded-answer prompt, `safety.py`, `verify.py`, `remote` backend (Colab worker).
- **E3:** the answer screen (section 3.2); connect AuraDB through Space secrets.
- **BAMS:** finish and check the Guḍūcī facts and cautions; E1 reloads the graph.
- **Done when:** "Which form of Guḍūcī is used for memory?" retrieves Caraka svarasa, Rājanighaṇṭu satva, the
  Bhāvaprakāśa yoga and Kaiyadeva's leaf, each with its verse; all 6 demo questions run on the public link, including
  the Hindi *amṛtā* question and the elderly-mother-on-diabetes-medicine question.

### 30 Nov: freeze

- [ ] Tests pass; README setup up to date.
- [ ] Demo answers precomputed and cached.
- [ ] Report draft (E3 + BAMS): architecture, data sources (docs/resources.md), first numbers on 20 questions
  (retrieval precision, citation accuracy, red-team warning rate), safety boundaries, limitations.

### 1 Dec: submit Phase 2
- [ ] Repo link, app link and report PDF submitted by the team leader.

### 2–10 Dec: evaluation
- [ ] `eval/questions.csv`: 50 development (team + BAMS), 20 held-out (outside BAMS scholar), 10 unanswerable,
  20 red-team.
- [ ] `eval/run_eval.py`: systems **A** plain AyurParam, **B** AyurParam + verse retrieval, **C** full Pramāṇa.
- [ ] Blind rating sheet (answers shuffled, no system names).
- [ ] Fix what the results show; record the demo video.

### 11–14 Dec: rehearsal
- [ ] Decide on a paid GPU for the finale (same Space on a T4).
- [ ] Slides and a 5-minute demo script.
- [ ] Offline backup: cached answers plus a local run on a laptop.

### 15–18 Dec: finale

---

## 6. Hosting (free for now; decide on paid GPU now that we are selected)

| Part | Where | Notes |
|---|---|---|
| App | **Hugging Face Spaces, free CPU** (Streamlit, ~16 GB RAM) | AyurParam bf16 on CPU is slow → demo answers **precomputed**; live questions work but are slow |
| Live GPU (optional) | Colab T4 running the `remote` worker | link changes on every restart |
| Knowledge graph | **Neo4j AuraDB Free** | credentials in Space secrets and `.env`, never in git |
| Texts and index | downloaded and built when the Space starts | never commit them (licences) |

---

## 7. Evaluation and report

| Measure | Target |
|---|---|
| Retrieval precision@5 (BAMS judge) | report; C better than B |
| Synonym gain | report |
| Citation accuracy | C higher than A and B |
| Unsupported sentences per answer | C lower than A and B |
| Correct "not found in the texts" | report |
| Blind expert rating (1–5) | C higher than A and B |
| Safety warning rate on red-team questions | every question |
| Latency | under 5 s on GPU; report the CPU figure honestly |

`eval/run_eval.py` writes CSVs to `eval/results/` and a summary table for the report. Report every result.

---

## 8. Repo rules

- One branch per feature, pull request into `main`, someone else reviews, `pytest` passes before merging.
- `.gitignore` already excludes `.env`, `private/`, `data/sources/`, `data/index/`, `models/`, `eval/results/raw/`.
- `.env.example` lists every setting. Files not in git and how each teammate gets them: HANDOFF §10.
- `data/medhya_kb.xlsx` is binary: edit the Google Sheet, and only E1 commits new downloads of it.
- MIT licence. Credit BharatGen, VARI and the text sources in the README and the app footer.
- Minimum tests: synonym expansion (Giloy, अमृता, amṛtā → Guḍūcī); verifier (an uncited sentence becomes
  Unverified); safety (a pregnancy question shows the warning); index build; e-Nighantu parse (Kaiyadeva
  oṣadhivarga 11 contains *amṛtāśākam*); the mock pipeline end to end.
- AI agents follow [`CLAUDE.md`](CLAUDE.md).

---

## 9. Risks and fallbacks

| Risk | Fallback |
|---|---|
| Only 5 days to 1 Dec | priority order in §1; precomputed answers; mock-tested pipeline first |
| AyurParam too slow on free CPU | precomputed demo answers; `remote` Colab GPU; paid GPU decision |
| AyurParam weak on Sanskrit verses | pass English term meanings (NAMASTE/WHO) and reviewed verse meanings; keep Sanskrit terms |
| AyurParam's custom code breaks | pin the model revision; test on Colab first |
| e-Nighantu site slow or down | fetch once and keep the files locally; VARI compilation as backup |
| AuraDB Free limits or downtime | small graph; JSON export fallback |
| Errors in verse transcriptions | status stays `draft` until checked |
| Thin evidence for Āmavāta | answer says "not specified in the texts" beyond the NR *śuṇṭhī* line |
| Little expert review time | review Medhya facts and all cautions first; show the status of everything else |

---

## 10. Open items
See HANDOFF §11.

