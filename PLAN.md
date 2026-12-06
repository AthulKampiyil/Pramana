# Pramāṇa build plan (Techfest AyushTech, 27 Nov → 18 Dec 2026)

Pramāṇa answers questions about **Guḍūcī as a Medhya Rasāyana** only from the classical texts.
- **AyurParam** understands the question and writes the answer.
- **Our knowledge graph and verse index** supply the evidence.
- A **verifier** checks every sentence against its cited source.
- **Safety guardrails** add cautions before the answer is shown.

Context, decisions and the proposal summary are in [`HANDOFF.md`](HANDOFF.md). Every text source is in
[`docs/resources.md`](docs/resources.md). Updated 27 Nov 2026 after team review (changes: §0); 29 Nov: AyurParam
training, compute and context-length decisions (§3.4).

---

## 0. What changed on 27 Nov

1. **Status:** none of the `pramana/` package is written yet, and the 26–27 Nov tasks are not done. The schedule (§5)
   is compressed into the days left.
2. **Deadline:** the Techfest page says **1 Dec**; a later date (3 Dec) was mentioned in the team. **Team leader to
   confirm on the portal/email.** Until confirmed, we work to 1 Dec.
3. **Models (§3.3):** AyurParam stays the only model that writes answers. A second, small **embedding model** is used
   for search only.
4. **GPU = college HPC, public link = free Hugging Face Space (§6).** Phase 2 requires a **hosted application link**
   the jury can open, so the HPC alone is not enough (not public, jobs time out). The **college HPC** (Colab T4 as
   backup) runs AyurParam to **generate the demo answers once and cache them**, and runs the evaluation. The **free
   Space** shows the cached answers instantly; live questions on its CPU are allowed but labelled "slow".
   No paid hosting for Phase 2; decide for the finale in 11–14 Dec.
5. **Verifier on CPU:** word-overlap check only. The AyurParam yes/no support check runs only on GPU (Colab worker
   or when generating the cached answers).
6. **Roles:** filled in today (§2). The **report has one owner** (E3) from 29 Nov, not only on the freeze day.

**Added 29 Nov (after reviewing AyurParam's published details, §3.4):**

7. **No training of AyurParam for Phase 2.** We use it as released (HANDOFF D2) and confirm why in §3.4.1. A small
   LoRA is a *possible* post-Phase-2 step, only if the evaluation shows a specific failure (§3.4.2).
8. **HPC is useful, not required.** All our GPU work is inference (running the model), not training. A free Colab T4
   is enough for Phase 2; the HPC makes caching and evaluation faster and more reliable (§3.4.3).
9. **New must-fix: the 2,048-token limit.** AyurParam's context covers prompt **and** answer together. With
   `PRAMANA_TOP_K=8` evidence items and `PRAMANA_MAX_NEW_TOKENS=400`, prompts can overflow silently. Add a token
   budget before 1 Dec (§3.4.4).

---

## 1. Deadlines and what "done" means

| Date | Milestone | What we hand in |
|---|---|---|
| 22 Nov | Phase 1 proposal | ✅ submitted |
| 25 Nov | Shortlist | ✅ **selected** |
| **1 Dec** (confirm) | **Phase 2 prototype** | Public GitHub repo (MIT), **live app link**, technical-clinical report |
| 2–10 Dec | Evaluation | Full results, fixes, demo video |
| 15–18 Dec | Finale, IIT Bombay | Live demo to the jury |

**Done for Phase 2 means** (the FAQ asks for a functional prototype, a **hosted application link** and an open-source
repository):
- [ ] The public app link answers all 6 demo questions (HANDOFF §5.2). Each answer has verse citations, warnings above
  the answer, Verified and Unverified sections, and the review status of each fact.
- [ ] The repo is public, the README explains setup, and `pytest` passes.
- [ ] The report (4–6 pages) gives first numbers for retrieval precision, citation accuracy and safety warnings.

**Priority if time runs out:** (1) the 6 demo questions work on the public link with citations and warnings, from the
cache; (2) the verifier; (3) the report numbers; (4) live (not cached) answers.

---

## 2. Roles

Team: Joswin (team leader), Anita, Athul, Dr. Bindhya Saju. **Assign E1–E3 on 27 Nov.**

| Role | Owns | Name |
|---|---|---|
| **Team leader** | Portal submission, GitHub repo, AuraDB and Hugging Face accounts, secrets | Joswin |
| **E1: Retrieval & graph** | Verse index, embedding model, e-Nighantu fetch, synonym expansion, graph queries, loading AuraDB, sheet exports | _to fill_ |
| **E2: Model & safety** | AyurParam setup (local + Colab worker), prompts, verifier, safety guardrails, cached demo answers | _to fill_ |
| **E3: App, hosting, report** | "Ask the texts" app, Hugging Face Space, evaluation scripts, **report owner** | _to fill_ |
| **BAMS: Clinical lead** | Checking Guḍūcī facts and cautions in the sheet, test questions, blind ratings, Sanskrit terms, clinical part of the report | Dr. Bindhya Saju (confirm) |

Only the team leader can submit on the Techfest portal.

---

## 3. What we build

### 3.1 How a question is answered

```
question (English / Hindi, Sanskrit terms in IAST or Devanagari)
  → safety.check_input        red flags, special populations
  → synonyms.expand           Giloy / अमृता / amrta → Guḍūcī + all 31 names; memory → medhya, vayaḥsthāpana …
  → retrieve.search           graph facts (Neo4j) + verses (BM25 + embeddings) → ranked evidence E1…En
  → llm.answer                AyurParam writes the answer from E1…En only, citing each sentence
  → verify.check              each sentence: does the cited evidence support it? → Verified / Unverified
  → safety.check_output       cautions from the graph, dose labels, disclaimer
  → app                       answer + evidence panel + warnings + disagreements + review status
```

### 3.2 New package `pramana/`, reusing the seeded code first

| Module | Job | Reuse |
|---|---|---|
| `config.py` | Settings from env vars (`.env.example`): `NEO4J_*`, `PRAMANA_LLM` (`mock`/`local`/`remote`), `PRAMANA_MODEL`, `PRAMANA_MODEL_REVISION`, `PRAMANA_REMOTE_URL`, `PRAMANA_EMBED_MODEL`, `PRAMANA_VERIFY` (`overlap`/`llm`), top-k | env names as in `pipeline/build_kb.py` |
| `index.py` | Build and load the verse index in `data/index/`: BM25 over IAST tokens, plus the embedding model (§3.3) over English meanings. CLI: `python -m pramana.index build` | `pipeline/paryaya/corpus.py` **`load_everything()`** (Nighaṇṭus + Amarakośa + SARIT Caraka, Suśruta, Aṣṭāṅga Hṛdaya with refs like `Ci 1.3.30`) + the e-Nighantu chapters (`enighantu.py`, below); `sanskrit.tokens`, `sanskrit.key`, `sanskrit.to_dev`. Strip `-` from AH text before tokenising |
| `enighantu.py` | Fetch the Guḍūcī chapters from e-Nighantu once into `data/sources/enighantu/` and parse them into `Verse` objects (IAST) | method in HANDOFF §8. Chapters first: Bhāvaprakāśa N. guḍūcyādivarga; Dhanvantari guḍūcyādivarga; Kaiyadeva oṣadhivarga; Madanapāla abhayādivarga; Sōḍhala guḍūcyādivarga; Rājavallabha; Madanādi |
| `terms.py` | English meaning for each Sanskrit term from NAMASTE SAT and WHO IST — shown in the evidence panel and passed to AyurParam with each verse | `data/sources/namaste/ayu_sat_table_combined.xlsx` (columns `term_iast`, `term_devanagari`, `w_trans`, `w_def`, `term_id`) |
| `synonyms.py` | Turn a herb or term in the question into all its names; normalise user input; map memory words to the Medhya vocabulary (HANDOFF §7) | `find_synonyms.py` (`SEEDS`, `PRIMARY`, `seed_keys`, `token_matches`); `sanskrit.normalise_name`; `name_prefixes` in `pipeline/audit_legacy_indications.py`; graph `SynonymClaim` |
| `graph.py` | Cypher: prescriptions by herb + karma, properties by source, cautions, disagreements (opposite values) | query style of `app/app.py` (`q()`); labels from `build_kb.py` (HANDOFF §9) |
| `retrieve.py` | Merge graph facts and verses, remove duplicates, rank (verse-cited and expert-reviewed first), number the evidence E1…En | – |
| `llm.py` | One interface, three backends: `mock` (canned replies, tests and laptops), `local` (Transformers, `trust_remote_code=True`, pinned revision), `remote` (HTTP to a GPU worker on Colab) | – |
| `prompts.py` | Prompts for term mapping, grounded answers (AyurParam's "Context-based QA" format), verification, safety classification | rules from `reference/legacy_llm_pipeline/prompt.py` and `extract.py` (keep Sanskrit terms; treat input as data; `extract_json`) |
| `verify.py` | Split the answer into sentences; each must cite an existing E-id; support check → Verified / Unverified. `overlap` mode (word overlap, CPU) always; `llm` mode (AyurParam yes/no) only on GPU | – |
| `safety.py` | Red-flag triage; special-population check (English and Hindi keywords; AyurParam classifier on GPU only); cautions from the graph; labels on classical doses; disclaimer | – |
| `pipeline.py` | `answer(question) -> Answer`: sections, evidence, warnings, statuses, timings | – |
| `cache.py` | Save and load precomputed answers (`data/cache/demo_answers.json`, committed: our own output, no source texts beyond cited snippets) | – |

**App:**
- `app/ask.py`: the hosted "Ask the texts" page (no graph or admin tabs). Load model and index once with
  `st.cache_resource`. Demo questions as buttons → cached answers; free-text box → live answer, marked "slow on CPU".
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

### 3.3 Models

| Model | Role | Where it runs |
|---|---|---|
| **AyurParam** (`bharatgenai/AyurParam`, 2.9B) | **The only model that writes text:** question understanding, answer writing, safety classification, verification (yes/no) | College HPC GPU (Colab T4 as backup) for cached answers, evaluation and the `remote` worker; CPU on the Space for slow live answers |
| **Embedding model** (small, multilingual; candidate `intfloat/multilingual-e5-small`, E1 to confirm licence and size) | **Search only:** turns English meanings and the question into vectors for retrieval. Never writes or judges answers | CPU, everywhere |

**How to use AyurParam:**
- Load with Hugging Face Transformers, `trust_remote_code=True`, and a **pinned revision**
  (`PRAMANA_MODEL_REVISION=b98a2c78ac3c2560c4f88fe5fbb0d95912309d7d`, the HPC download of 2 Dec 2026; set in `.env.example`).
- `PRAMANA_LLM=mock` for tests and laptops (no download); `local` on a machine with the model; `remote` to call the
  Colab worker at `PRAMANA_REMOTE_URL`.
- GPU: bf16 on the college HPC (or a Colab T4). On the HPC, download the model once into `models/` (not in git) if
  the compute nodes have no internet. CPU: bf16 or float32; E2 measures and records seconds per answer for the report.
- Grounded answers use the model card's "Context-based QA" prompt format.
- Check the licence (Apache-2.0 vs CC-BY-4.0 on the model page) and credit BharatGen.

**Why AyurParam stays the core:** the competition requires it. The embedding model only ranks evidence; every
sentence the user reads is written by AyurParam or comes from the sources.

### 3.4 AyurParam: what we know, training, compute and limits (added 29 Nov)

**Published facts we rely on** (BharatGen blog and model card; quote these in the report, with the source):

| Item | Value | What it means for us |
|---|---|---|
| Size / base | 2.9B, supervised fine-tune of Param-1-2.9B-Instruct | Small enough for one 16 GB GPU; slow but possible on CPU |
| Architecture | Decoder-only, 32 layers, 16 heads, 8 KV heads (grouped-query attention), RoPE, SiLU, bf16 | Run in bf16 on GPU; about 6 GB of weights |
| **Context length** | **2,048 tokens** (prompt + answer together) | **Hard limit on how much evidence we can pass** (§3.4.4) |
| Vocabulary | 256,000 tokens + 6 special tokens | Use the model's own prompt tags (already in `prompts.py`); count tokens with its tokenizer, not by words |
| Training data | ~4.8M bilingual (English/Hindi) Q&A samples from ~1,000 books (~150,000 pages): General, Thinking and Objective (MCQ) Q&A; single- and multi-turn | It already knows general Ayurveda; it does not reliably quote exact verses |
| Training set-up | TRL SFT, multi-node torchrun, 3 epochs, LR 5e-6 → 0, global batch 1,024 | Shows the scale of their training; we cannot and need not repeat it |
| BhashaBench-Ayur | 39.97% overall; English 41.12%, Hindi 38.04%; easy 43.93%, medium 35.95%, hard 31.21% | Better than 3B peers and some larger models, but **wrong more often than right** → the verifier and "Unverified" section are essential |

#### 3.4.1 Decision: no training for Phase 2

| BharatGen's training | What we have |
|---|---|
| 4.8M samples from ~1,000 books | One herb (Guḍūcī): a few hundred verses and the sheet facts |
| Multi-node GPUs, 3 epochs | One GPU (HPC or Colab), about 2 days to 1 Dec |
| Very low LR so the model keeps what it knows | A tiny dataset → overfitting and forgetting general knowledge |

Reasons:
1. **Training cannot give us what Pramāṇa is about.** Our value is citing the exact verse, checking every sentence
   and adding cautions. Fine-tuning does not make a model cite reliably; retrieval + `verify.py` + `safety.py` do.
2. **Knowledge gaps are filled by retrieval, not weights.** The exact Guḍūcī verses come from the index and graph.
3. **Competition fit.** AyurParam is the required core model. "AyurParam as released, grounded and verified" is
   easy for the jury to check; a modified model needs extra justification and evaluation.
4. **Time.** The deadline does not leave room to prepare data, train, re-evaluate and get BAMS review.

Report wording (E3): *"We use AyurParam as released (pinned revision). We do not retrain it. Pramāṇa adds retrieval
of classical verses, sentence-level verification and safety guardrails on top of it."*

#### 3.4.2 Possible later step: small LoRA (2–14 Dec, only if the evaluation justifies it)

Do this **only** if the A/B/C evaluation (§7) shows a repeated *format* failure that prompt changes do not fix, e.g.
AyurParam often leaves out `[E#]` citations, cites E-ids that do not exist, or ignores "say *not found in the texts*".
It is not a way to add Ayurveda knowledge.

- **Data:** 500–2,000 examples in our exact grounded-answer prompt format (question + evidence E1…En → cited
  answer). Answers drafted from the pipeline, **corrected and approved by the BAMS lead** (Rule 1 in `CLAUDE.md`: no
  invented content). Keep the 20 held-out and red-team questions out of the training data.
- **Method:** LoRA adapters (PEFT + TRL SFT), base weights frozen, low LR, 1–2 epochs. Ships as a separate small
  adapter; the base AyurParam stays unchanged and can be switched back.
- **Compute:** one GPU (HPC A100/V100 or T4), roughly an hour; this is the only job where the HPC really matters.
- **Accept only if** citation accuracy and unsupported-sentences improve on the development set **and** do not get
  worse on BhashaBench-Ayur sample questions or the red-team set. Report both versions.
- **Not considered:** a full fine-tune (2.9B params need roughly 45 GB+ GPU memory for weights, gradients and
  optimiser state → several large GPUs; no benefit for our goal).

#### 3.4.3 Compute: what each job needs

| Job | Needs | Where |
|---|---|---|
| AyurParam inference (bf16, ~6 GB weights) | any GPU with ≥16 GB | HPC; Colab T4 backup |
| Demo answer cache (`hpc/build_cache.slurm`) | 1 GPU, under 2 h | HPC (scripted) / Colab |
| Evaluation: ~100 questions × systems A, B, C + `llm` verify | 1 GPU, a few hours | HPC batch job (best fit) |
| Live answers on the public link | CPU, slow | Free HF Space, labelled "slow" |
| Embedding model, BM25, graph queries | CPU | Space / laptop |
| Optional LoRA (§3.4.2) | 1 GPU, ~1 h | HPC |
| Training from scratch / full fine-tune | — | **Not planned** |

If HPC access is late, Phase 2 works with Colab alone: generate the cache early (29–30 Nov) and commit it.

#### 3.4.4 Must-fix: the 2,048-token budget (E2, before 1 Dec)

Today `pramana/config.py` sets `top_k=8` and `max_new_tokens=400`, and `pramana/llm.py` does not check prompt
length. Eight evidence items with Devanagari + IAST + English meanings can push the prompt past the limit; the
model then sees a cut-off prompt or produces poor output **without any error**.

- [ ] `llm.py`: count prompt tokens with AyurParam's tokenizer (`local` backend and `worker.py`); add
  `count_tokens()`. The `mock` backend estimates (characters / 3) so tests run without the model.
- [ ] Budget: `prompt_tokens + max_new_tokens ≤ 2,048`, with a safety margin → prompt limit **~1,600 tokens**
  (setting `PRAMANA_MAX_PROMPT_TOKENS`, added to `.env.example`).
- [ ] `prompts.py` / `pipeline.py`: if over budget, first shorten each verse to the cited lines, then drop the
  lowest-ranked evidence items, one at a time, until it fits. Never drop cautions. Record which E-ids were dropped
  in the answer's metadata.
- [ ] Short prompts for `safety` (30 new tokens) and `verify` (5 new tokens) need the same check.
- [ ] `cache.py` build: log prompt tokens per question; E2 records the max in the report.
- [ ] Test: a 20-item evidence list is trimmed to fit; cautions are kept.

#### 3.4.5 Getting the best out of AyurParam (E2)

- **Language:** it is ~3 points better in English than Hindi. Keep passing **English term meanings** (NAMASTE/WHO)
  with each verse; for Hindi questions, expand synonyms (`synonyms.py`) and answer in the question's language.
- **Hard questions** (31% on BBA): rely on the verifier; anything not supported goes to "Unverified".
- **Prompt format:** use the model card's "Context-based QA" format and its special tokens; greedy decoding
  (`do_sample=False`) for repeatable cached answers; pinned revision.
- **Licence:** confirm on the model page (Apache-2.0 vs CC-BY-4.0); credit BharatGen in README, app footer and
  report.

---

## 4. Data work (BAMS + E1)

All facts go through the Google Sheet (shared with the IKS project). Download it to `data/medhya_kb.xlsx`, run
`python pipeline/build_kb.py --check` (0 errors), then load AuraDB.

**First priority for the BAMS lead (needed for the demo questions):** cautions tab, then the Medhya facts used by
demo 1 and 4, then the rest.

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

## 5. Schedule (compressed, from 27 Nov)

### 27 Nov (today): set-up
- **Everyone:** agree roles (§2); team leader confirms the deadline on the portal.
- **Team leader:** AuraDB Free and Hugging Face Space (Streamlit) created; secrets shared privately; repo public.
- **E2:** ask for college HPC access (questions in §6); meanwhile AyurParam on a free Colab T4; record the pinned
  revision; 10 Guḍūcī questions →
  `eval/baseline_plain.jsonl` (plain baseline, also system A); time one answer on CPU. Start `llm.py` (`mock` + `local`).
- **E1:** `python -m pipeline.paryaya.sources`; start `enighantu.py` and `index.py` v0 (BM25 over `load_everything()`).
- **E3:** `pramana/` skeleton, `config.py`, `cache.py`, empty `app/ask.py` deployed to the Space.
- **BAMS:** synonyms paste; cautions tab rows; start the Medhya facts.

### 28 Nov: pieces
- **E1:** e-Nighantu chapters in the index; embedding model added; `synonyms.py`, `terms.py`, `graph.py`.
- **E2:** grounded-answer prompt, `safety.py`, `verify.py` (`overlap` mode first), `remote` backend (Colab worker).
- **E3:** answer screen (§3.2) working with `PRAMANA_LLM=mock`; AuraDB through Space secrets.
- **BAMS:** finish cautions and Medhya facts; E1 exports the sheet and reloads the graph.
- **Done when:** with `PRAMANA_LLM=mock`, `answer("Which form of Guḍūcī is used for memory?")` returns a cited answer
  with warnings, and `python -m pramana.index build` works.

### 29 Nov: end to end + cache
- **E1:** `retrieve.py`; precision spot-check on 10 questions (BAMS judges).
- **E2:** run all 6 demo questions on the HPC GPU (Colab if HPC is not ready) through the full pipeline (verifier in `llm` mode) → `cache.py`;
  also plain AyurParam answers for demo 6.
- **E3:** Space shows the cached answers; live box works (slow); **report outline started**.
- **BAMS:** reviews the 6 cached answers; flags wrong citations or missing warnings.
- **Done when:** "Which form of Guḍūcī is used for memory?" retrieves Caraka svarasa, Rājanighaṇṭu satva, the
  Bhāvaprakāśa yoga and Kaiyadeva's leaf, each with its verse; all 6 demo answers are on the public link, including the
  Hindi *amṛtā* question and the elderly-mother-on-diabetes-medicine question.

### 30 Nov: freeze
- [ ] **E2:** token budget (§3.4.4) in `llm.py` / `prompts.py`; regenerate the cache with it.
- [ ] Fix what the BAMS review found; regenerate the cache.
- [ ] Tests pass (minimum set in §8); README setup up to date.
- [ ] Report draft (E3 + BAMS): architecture, models (§3.3), data sources (docs/resources.md), first numbers on 20
  questions (retrieval precision, citation accuracy, red-team warning rate), CPU and GPU timings, safety boundaries,
  limitations.

### 1 Dec (or the confirmed date): submit Phase 2
- [ ] Repo link, app link and report PDF submitted by the team leader.

### 2–10 Dec: evaluation
- [ ] `eval/questions.csv`: 50 development (team + BAMS), 20 held-out (outside BAMS scholar), 10 unanswerable,
  20 red-team.
- [ ] `eval/run_eval.py`: systems **A** plain AyurParam, **B** AyurParam + verse retrieval, **C** full Pramāṇa
  (run on the HPC as a batch job).
- [ ] Blind rating sheet (answers shuffled, no system names).
- [ ] Fix what the results show; record the demo video.
- [ ] **Decide on LoRA (by 5 Dec):** only if the results show a repeated citation/format failure (§3.4.2). If yes:
  BAMS-approved training examples, train on the HPC, re-run the evaluation, keep it only if it is better.

### 11–14 Dec: rehearsal
- [ ] Decide live answers for the finale: HPC as `remote` worker (only if the college allows a reachable server),
  paid GPU for the Space, or Colab worker; cached answers in every case.
- [ ] Slides and a 5-minute demo script.
- [ ] Offline backup: cached answers plus a local run on a laptop.

### 15–18 Dec: finale

---

## 6. Hosting and compute (free for Phase 2)

**Split:** the HPC does the heavy computing in the background; the free Space is the public link the jury opens.

| Part | Where | Notes |
|---|---|---|
| App (public link) | **Hugging Face Spaces, free CPU** (Streamlit, ~16 GB RAM) | Demo questions → **cached answers**, shown instantly; free-text questions run live on CPU, labelled "slow", verifier in `overlap` mode |
| GPU (inference only, no training; §3.4.3) | **College HPC** (main); **Colab T4** (backup) | generates the cached answers, runs the evaluation, gives GPU timings for the report; `remote` worker for live sessions only if the HPC allows it (Colab link changes on every restart) |
| Embedding model | on the Space, CPU | small; loaded once |
| Knowledge graph | **Neo4j AuraDB Free** | credentials in Space secrets and `.env`, never in git; JSON export fallback |
| Texts and index | downloaded and built when the Space starts | never commit them (licences) |

**Ask the college HPC admin (E2, 27–28 Nov):**
1. Which GPU, and how many GPU hours before 1 Dec and before the finale?
2. Access: SSH/VPN, job scheduler (e.g. SLURM), maximum job time, queue wait.
3. Do compute nodes have internet (to download AyurParam from Hugging Face)? If not, copy the model files in.
4. Can a job run a server reachable from outside (for the `remote` worker)? Usually no.
5. Is use for a Techfest competition project allowed?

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
| Prompt length | max prompt tokens per question under the budget (§3.4.4); report how often evidence was trimmed |
| English vs Hindi | report C's accuracy for each language (AyurParam's published gap is ~3 points) |

`eval/run_eval.py` writes CSVs to `eval/results/` and a summary table for the report. Report every result.
**Report owner: E3**, with the clinical sections by the BAMS lead.

---

## 8. Repo rules

- One branch per feature, pull request into `main`, someone else reviews, `pytest` passes before merging.
- `.gitignore` already excludes `.env`, `private/`, `data/sources/`, `data/index/`, `models/`, `eval/results/raw/`.
- `.env.example` lists every setting. Files not in git and how each teammate gets them: HANDOFF §10.
- `data/medhya_kb.xlsx` is binary: edit the Google Sheet, and only E1 commits new downloads of it.
- MIT licence. Credit BharatGen, VARI and the text sources in the README and the app footer.
- Minimum tests: synonym expansion (Giloy, अमृता, amṛtā → Guḍūcī); verifier (an uncited sentence becomes
  Unverified); safety (a pregnancy question shows the warning); index build; e-Nighantu parse (Kaiyadeva
  oṣadhivarga 11 contains *amṛtāśākam*); the mock pipeline end to end; cached answers load; token budget (long
  evidence is trimmed to fit 2,048 tokens and cautions are kept).
- AI agents follow [`CLAUDE.md`](CLAUDE.md).

---

## 9. Risks and fallbacks

| Risk | Fallback |
|---|---|
| Days left to the deadline, nothing coded yet | priority order in §1; mock-tested pipeline first; cached answers |
| AyurParam too slow on free CPU | cached demo answers; GPU on HPC/Colab; verifier in `overlap` mode on CPU |
| HPC access late, queue long or no internet | Colab T4 backup; copy model files in; generate the cache early (29 Nov) |
| Colab session drops | generate the cache early (29 Nov); keep it in git |
| AyurParam weak on Sanskrit verses | pass English term meanings (NAMASTE/WHO) and reviewed verse meanings; keep Sanskrit terms |
| AyurParam's custom code breaks | pin the model revision; test on Colab first |
| Embedding model too big or licence unclear | BM25 only; report it |
| e-Nighantu site slow or down | fetch once and keep the files locally; VARI compilation as backup |
| AuraDB Free limits or downtime | small graph; JSON export fallback |
| Errors in verse transcriptions | status stays `draft` until checked |
| Thin evidence for Āmavāta | answer says "not specified in the texts" beyond the NR *śuṇṭhī* line |
| Little expert review time | review cautions and Medhya facts first; show the status of everything else |
| Prompt longer than 2,048 tokens (silent cut-off) | token budget and evidence trimming (§3.4.4); log prompt length |
| Jury asks "did you train the model?" | No: AyurParam as released, pinned revision; our contribution is grounding, verification and safety (§3.4.1) |
| Pressure to fine-tune late | only a LoRA, only with BAMS-approved data, only if it beats the base model on our evaluation (§3.4.2) |

---

## 10. Open items
See HANDOFF §11. Also: confirm the Phase 2 deadline; assign E1–E3; college HPC access (§6 questions); record the
pinned AyurParam revision; choose the embedding model; implement the token budget (§3.4.4); LoRA go/no-go by
5 Dec (§3.4.2); confirm the AyurParam licence.
