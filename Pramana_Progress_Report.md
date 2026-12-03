# Pramāṇa — Project Progress & Structure Report

**Evidence-Grounded Question Answering on Guḍūcī as a Medhya Rasāyana, Built on AyurParam**  
*Techfest IIT Bombay 2026 · AyushTech Innovate · Phase 2 Status Report*

| Project Field | Details |
|---|---|
| **Project Name** | Pramāṇa ("valid means of knowledge") |
| **Competition** | Techfest IIT Bombay 2026 — AyushTech Innovate |
| **Report Date** | 30 November 2026 |
| **Repository / Branch** | `https://github.com/AthulKampiyil/Pramana` (branch: `main`, HEAD: `cd7b597`) |
| **Licence & Core Model** | MIT Licence (code) · Core LLM: `bharatgenai/AyurParam` (2.9B parameters, un-retrained) |
| **Team** | Joswin (Team Leader), Anita, Athul, Dr. Bindhya Saju (BAMS Clinical Lead) |
| **Phase 2 Deadline** | 1 December 2026 (confirming portal date vs. 3 Dec mention) |

---

## 1. Executive Summary

Pramāṇa is an evidence-grounded Ayurvedic question-answering web application focused in depth on **Guḍūcī (*Tinospora cordifolia* / Giloy) as a Medhya Rasāyana**. Built on BharatGen's **AyurParam (2.9B)**, Pramāṇa enforces strict source provenance: every user query passes through safety triage, multilingual/multi-script synonym expansion, hybrid retrieval (knowledge graph + classical verse index), grounded generation with mandatory per-sentence citations (`[E1…En]`), post-generation verification (splitting outputs into **Verified** and **Unverified** sections), and safety guardrails.

> **Current Readiness Snapshot (as of commit `cd7b597`):**  
> All core Python software modules (`pramana/`), the public Streamlit application (`app/ask.py`), the knowledge-graph viewer (`app/app.py`), HPC SLURM/setup automation (`hpc/`), Hugging Face Space deployment scripts (`deploy/`), the 3-system evaluation harness (`eval/run_eval.py`), and 48 automated mock-mode tests have been implemented and merged into `main`. Remaining work is operational and clinical: running AyurParam on the college HPC GPU (or Colab T4) to generate real cached demo answers and evaluation numbers, completing BAMS scholar verification of verses/cautions, adding remaining e-Nighantu book URLs, and publishing secrets/data to the live Hugging Face Space and Neo4j AuraDB.

### Competition Timeline & Milestone Status

| Date | Milestone | Deliverables | Current Status |
|---|---|---|---|
| 22 Nov 2026 | Phase 1 Proposal | Proposal submission for AyushTech Innovate | ✅ Completed (Submitted) |
| 25 Nov 2026 | Shortlist | Selection for Phase 2 prototype round | ✅ Completed (Selected) |
| **1 Dec 2026** | **Phase 2 Prototype** | Public GitHub repo (MIT), live HF Space app link, 4–6 page technical-clinical report | Code complete; GPU cache, live Space & report numbers pending |
| 2–10 Dec 2026 | Full Evaluation | 50 dev + 20 held-out + 10 unanswerable + 20 red-team questions, fixes, demo video | Runner & 25 starter questions ready; BAMS expansion pending |
| 15–18 Dec 2026 | IIT Bombay Finale | Live jury demonstration, slides, offline backup | Upcoming |

---

## 2. Chronological Development History (Git Log)

Development progressed from repository seeding on 26 November 2026 through three structured implementation phases merged via Pull Request #1 into `main` on 28 November 2026:

| Commit | Date & Author | Summary of Changes |
|---|---|---|
| `6fd1546` | 26 Nov · Athul Kampiyil | Initial commit adding the MIT `LICENSE` file. |
| `2053947` | 26 Nov · Athul Kampiyil | Seeded repository from the IKS Ayurveda research repo: `PLAN.md`, `HANDOFF.md`, `CLAUDE.md`, `docs/resources.md`, `docs/synonym_finder_guide.md`, `data/medhya_kb.xlsx`, `data/synonym_candidates.xlsx`, `data/legacy/`, `pipeline/` (`build_kb.py`, `make_sheet.py`, `kb_stats.py`, `audit_legacy_indications.py`, `paryaya/*`), `app/app.py`, `reference/legacy_llm_pipeline/`, and starter tests. |
| `45520ed` | 27 Nov · Joswin M J | Added `Submission.pdf` (Phase 1 proposal) and reference update to `extract.py`; linked `Submission.pdf` in `PLAN.md`. |
| `31a8ea6` | 27 Nov · Anita George | Updated `PLAN.md` and `.env.example` after team review: defined AyurParam-only text generation, search-only embedding model, compressed schedule, overlap verifier on CPU, and E3 report ownership. |
| `2042c97` | 27 Nov · Anita George | Documented compute/hosting split in `PLAN.md`: college HPC (Colab T4 backup) for GPU cache/eval + free Hugging Face CPU Space for public jury link. |
| `c270a2b` | 28 Nov · Anita George | **Phase 1 implementation:** `pramana/` core skeleton (`config.py`, `schema.py`, `textutil.py`, `llm.py` with `mock`/`local`/`remote` backends, `worker.py` HTTP GPU server, `cache.py`), `data/demo_questions.json`, `hpc/` scripts (`setup.sh`, `build_cache.slurm`, `worker.slurm`, `README.md`), `requirements-gpu.txt`, and `tests/test_core.py`. |
| `a76b67f` | 28 Nov · Anita George | **Phase 2 implementation:** `synonyms.py`, `graph.py`, `index.py` (BM25 + optional embeddings), `enighantu.py`, `terms.py`, `retrieve.py`, `prompts.py`, `verify.py`, `safety.py`, `pipeline.py`, public `app/ask.py`, `data/proposed/pramana_cautions.csv`, and `tests/test_pipeline.py`. |
| `4b6e6a2` | 28 Nov · Anita George | **Phase 3 implementation:** `eval/run_eval.py` (systems A/B/C + blind rating/judging CSVs), `eval/questions.csv` (5 demo + 20 red-team), Hindi child safety regex fix (`\b` after Devanagari vowel signs), `deploy/` Hugging Face Space scripts, `docs/report_outline.md`, and `docs/STATUS.md`. |
| `cd7b597` | 28 Nov · Anita George | Merged Pull Request #1 (`AthulKampiyil/feat/pramana-core`) into `main`. |

---

## 3. Complete Project Structure

### 3.1 Full Directory & File Tree

```text
Pramana/
├── .env.example                      # Template for Neo4j, LLM backend, HPC worker, & embedding env vars
├── .gitattributes                    # Line-ending / attribute config
├── .gitignore                        # Excludes .env, private/, data/sources/, data/index/, models/, logs/
├── CLAUDE.md                         # Rules for AI coding agents (no invented verses, sheet is truth)
├── HANDOFF.md                        # Context, 16 team decisions (D1–D16), proposal §5 summary, resources
├── LICENSE                           # MIT Licence
├── PLAN.md                           # Build plan, compressed schedule, compute split, evaluation targets
├── README.md                         # Project overview, setup commands, architecture diagram, credits
├── Submission.pdf                    # Submitted Techfest Phase 1 proposal PDF
├── requirements.txt                  # Core CPU/app dependencies (Python 3.12)
├── requirements-gpu.txt              # Extra GPU/HPC packages (torch, transformers, accelerate, bitsandbytes)
│
├── pramana/                          # Core Pramāṇa QA package (built in Phases 1–2)
│   ├── __init__.py                   # Package metadata (__version__ = '0.1.0')
│   ├── config.py                     # Settings dataclass & .env / env var loader
│   ├── schema.py                     # Dataclasses: Evidence, Sentence, Warning, Disagreement, Answer
│   ├── textutil.py                   # NFC, IAST<->Devanagari, ASCII folding, stopwords, sentence splitter
│   ├── synonyms.py                   # Multi-script herb matching & Medhya/form/property concept expansion
│   ├── graph.py                      # SheetKB (medhya_kb.xlsx) & Neo4jKB (AuraDB) dual fact/caution loader
│   ├── enighantu.py                  # NIIMH/CCRAS e-Nighantu chapter fetcher & Roman-to-IAST parser
│   ├── terms.py                      # NAMASTE SAT Sanskrit->English terminology lookup
│   ├── index.py                      # BM25 verse index (~33k verses) + optional sentence-transformers embedder
│   ├── retrieve.py                   # Evidence merger, deduplicator, ranker, E1..En tagger & disagreements
│   ├── prompts.py                    # Prompt templates (answer, support, safety, plain) & injection guards
│   ├── llm.py                        # Unified LLM interface: MockLLM, LocalLLM, RemoteLLM
│   ├── worker.py                     # ThreadingHTTPServer GPU worker (/health, /generate, Bearer auth)
│   ├── verify.py                     # Sentence citation & word-overlap / LLM verification, dose labelling
│   ├── safety.py                     # Emergency triage, EN/HI special populations, herb cautions, disclaimer
│   ├── cache.py                      # Precomputed demo_answers.json builder, loader & lookup
│   └── pipeline.py                   # End-to-end answer(question) orchestrator & CLI entrypoint
│
├── app/                              # Streamlit web interfaces
│   ├── ask.py                        # Public 'Ask the texts' app (hosted on Hugging Face Space)
│   └── app.py                        # Team/expert Medhya Rasāyana Knowledge Base viewer (Neo4j, 6 tabs)
│
├── pipeline/                         # Seeded IKS data engineering & Sanskrit corpus utilities
│   ├── build_kb.py                   # Validates data/medhya_kb.xlsx (--check) & loads Neo4j (:KB nodes)
│   ├── make_sheet.py                 # One-time initial workbook generator (vocabularies & dropdowns)
│   ├── kb_stats.py                   # Markdown coverage & review-status summary generator for the sheet
│   ├── audit_legacy_indications.py   # Finds classical verse support for legacy_unsourced indication rows
│   └── paryaya/                      # Open-text acquisition & Paryāya Finder synonym discovery
│       ├── sources.py                # Downloads SARIT XML, GRETIL txt, MW, WHO IST PDF, NAMASTE Excel
│       ├── corpus.py                 # Parses GRETIL & SARIT TEI XML into Verse objects (CS, SS, AH, RN, etc.)
│       ├── sanskrit.py               # Monier-Williams index builder, sandhi/compound helpers, transliteration
│       └── find_synonyms.py          # Automated synonym extractor & confidence scorer -> synonym_candidates.xlsx
│
├── data/                             # Curated datasets & runtime directories
│   ├── demo_questions.json           # 5 core demo scenarios (with plain=true flag for demo 6 comparison)
│   ├── medhya_kb.xlsx                # Master knowledge sheet (exported from shared Google Sheet)
│   ├── synonym_candidates.xlsx       # Paryāya Finder output (incl. 31 Guḍūcī synonyms from Rājanighaṇṭu)
│   ├── legacy/                       # Earlier team tables (condition_map.csv, relations_atomic.csv)
│   ├── proposed/                     # Agent-drafted rows awaiting BAMS review
│   │   ├── .gitkeep
│   │   └── pramana_cautions.csv      # 4 draft Guḍūcī cautions (liver, autoimmune, diabetes, pregnancy)
│   ├── cache/  (created at build)    # Precomputed demo_answers.json (to be committed after HPC run)
│   ├── sources/ (gitignored)         # Downloaded SARIT/GRETIL/WHO/NAMASTE/e-Nighantu raw files (~60 MB)
│   └── index/   (gitignored)         # Built BM25 pickle index (verses.pkl)
│
├── eval/                             # Comparative evaluation suite (Systems A, B, C)
│   ├── questions.csv                 # 25 starter questions (5 demo + 20 EN/HI red-team)
│   └── run_eval.py                   # Runs A/B/C, generates answers, sentences, retrieval, blind sheets, summary
│
├── hpc/                              # College HPC cluster scripts (SLURM)
│   ├── README.md                     # HPC setup, cache build & SSH-tunneled worker instructions
│   ├── setup.sh                      # Creates .venv, downloads texts, builds index, downloads AyurParam weights
│   ├── build_cache.slurm             # SLURM GPU job: builds data/cache/demo_answers.json with verify=llm
│   └── worker.slurm                  # SLURM GPU job: runs token-authenticated HTTP worker on port 8765
│
├── deploy/                           # Hugging Face Spaces deployment
│   ├── README.md                     # Space configuration, Variables/Secrets & CPU runtime guide
│   ├── push_space.sh                 # Archives git HEAD, injects space_header.yml, force-pushes to HF Space
│   └── space_header.yml              # HF Space YAML frontmatter (Streamlit 1.67.0, Python 3.12, MIT)
│
├── docs/                             # Engineering & clinical documentation
│   ├── STATUS.md                     # Detailed built vs. pending tracker by team role (28 Nov)
│   ├── report_outline.md             # 9-section Phase 2 report blueprint mapped to repo artifacts
│   ├── resources.md                  # Inventory of classical texts, commentaries, dictionaries & licences
│   └── synonym_finder_guide.md       # How to run & review Paryāya Finder outputs
│
├── reference/                        # Archival reference scripts
│   └── legacy_llm_pipeline/          # Old extraction code kept for prompt design principles
│       ├── extract.py
│       └── prompt.py
│
└── tests/                            # Pytest test suite
    ├── __init__.py
    ├── test_core.py                  # Config, MockLLM, textutil, HTTP worker round-trip, cache, demo JSON
    ├── test_pipeline.py              # Synonyms, verifier, EN/HI safety, 20/20 redteam, index, e-Nighantu, E2E
    ├── test_corpus_samhitas.py       # SARIT ref conversion & key CS/AH/SS Medhya verse checks
    └── test_sheet_check.py           # Sheet validation & regression guard against unknown dravya_id
```

### 3.2 Runtime & Excluded Directories (`.gitignore`)

To comply with source text licences (GRETIL CC BY-NC-SA 4.0, e-Nighantu All Rights Reserved, VARI private compilation) and keep credentials secure, the following artefacts are excluded from git and generated or shared separately:
- **`.env`** — Stores Neo4j AuraDB credentials, `PRAMANA_LLM` mode, model revision, and worker tokens (copied from `.env.example`).
- **`private/`** — Holds VARI's Guḍūcī verse compilation (`Guduchi_Medhya_Rasayana_References.docx`, pp. 287–290).
- **`data/sources/` & `data/index/`** — Downloaded open texts (~60 MB via `python -m pipeline.paryaya.sources`) and compiled BM25 index (`verses.pkl`).
- **`models/`, `eval/results/raw/`, `logs/`** — Local AyurParam weights (`models/AyurParam/`), raw evaluation outputs, and SLURM job logs.

---

## 4. Detailed Technical Breakdown of Completed Work

### 4.1 Core Orchestration, Configuration & Schemas (`pramana/`)

| Module | Responsibility & Key Implemented Features |
|---|---|
| `config.py` | Defines `Settings` dataclass and `get_settings()` with a built-in zero-dependency `.env` parser. Controls LLM backend (`mock`/`local`/`remote`), model ID/revision/local path, 4-bit quantization flag, device, max tokens, remote worker URL/token, search-only embed model, verifier mode (`overlap`/`llm`), `top_k`, and Neo4j AuraDB connection parameters. |
| `schema.py` | Defines structured dataclasses: `Evidence` (fact vs. verse, IAST/Devanagari, translation, extracted facts, NAMASTE term dictionary, weakest review status, claim IDs), `Sentence` (text, citations, verified flag, reason, `dose_label`), `Warning` (`emergency`/`population`/`caution`/`dose`), `Disagreement`, and `Answer` (with JSON `to_dict()`/`from_dict()` round-tripping for caching). |
| `textutil.py` | Unicode NFC normalization, Devanagari↔IAST transliteration via `indic_transliteration`, ASCII phonetic folding (`fold()`: e.g., `'Guḍūcī'` / `'Guduchi'` → `'guduci'`), stopword-filtered content tokens, and abbreviation-aware sentence splitting (`split_sentences()`) that preserves trailing `[E1, E2]` citations and ignores abbreviations like `no.` or `e.g.`. |
| `pipeline.py` | Implements `answer(question, llm, include_plain, verify_mode, top_k) -> Answer` plus a CLI entrypoint (`python -m pramana.pipeline`). Orchestrates input safety → synonym parsing → evidence retrieval & disagreement detection → herb cautions → AyurParam generation → verification → optional plain-LLM comparison → per-stage timing. |

### 4.2 AyurParam Backends, GPU Worker & Answer Cache

Per team decisions (D2, `PLAN.md` §6), AyurParam (`bharatgenai/AyurParam`, 2.9B) is used un-retrained as the sole text-generating model, supported by three interchangeable backends and an answer cache:
- **Unified LLM Interface (`pramana/llm.py`):** Provides `MockLLM` (deterministic evidence-stitching backend for CI/testing/laptops that never invents content), `LocalLLM` (loads Hugging Face Transformers with `trust_remote_code=True`, optional pinned `PRAMANA_MODEL_REVISION`, offline `models/AyurParam` path, CUDA `bf16`, optional 4-bit `BitsAndBytesConfig`, or CPU `float32`, applying the model's `chat_template`), and `RemoteLLM` (HTTP client calling `/health` and `/generate` with Bearer token authentication).
- **HTTP GPU Worker (`pramana/worker.py`):** Standard-library `ThreadingHTTPServer` exposing `GET /health` and `POST /generate` behind a `threading.Lock` (serializing GPU inference) and optional `PRAMANA_REMOTE_TOKEN` Bearer verification, designed to run on a college HPC GPU node behind an SSH tunnel.
- **Precomputed Answer Cache (`pramana/cache.py` & `data/demo_questions.json`):** Generates, saves, and loads `data/cache/demo_answers.json` with whitespace/case-normalized question keys. Supports `--no-plain` or full plain-AyurParam comparison (demo 6) so the free CPU Hugging Face Space serves all 5 demo questions + plain comparisons instantaneously.
- **HPC Automation (`hpc/`):** `setup.sh` automates Python venv creation, requirements installation, source text download, verse index build, and `snapshot_download` of `bharatgenai/AyurParam` (printing the exact commit SHA to pin). `build_cache.slurm` runs demo caching on GPU with `PRAMANA_VERIFY=llm` and `HF_HUB_OFFLINE=1`; `worker.slurm` starts a 4-hour authenticated GPU HTTP server with auto-generated session token.

### 4.3 Synonym Expansion, Knowledge Graph & Corpus Retrieval

| Module | Implemented Behaviour |
|---|---|
| `synonyms.py` | Builds a multi-source name table from `data/medhya_kb.xlsx` (`dravyas`, `synonyms`), `data/synonym_candidates.xlsx` (Paryāya Finder output including 31 Rājanighaṇṭu names), and `COMMON_NAMES` (`Giloy`, `गिलोय`, `Guduchi`, `Tinospora cordifolia`). Detects Hindi (Devanagari) vs. English, transliterates Devanagari queries to IAST, matches declined Sanskrit stems (`_stem_match`: e.g., `guḍūcyāḥ` → Guḍūcī), extracts sheet condition names, and expands 7 English/Hindi concept clusters (`medhya`, `rasayana`, `form`, `vehicle`, `properties`, `why`, `dose`) into `HANDOFF` §7 Sanskrit search terms. |
| `graph.py` | Provides `SheetKB` (reads `data/medhya_kb.xlsx` directly via `pandas`) and `Neo4jKB` (queries Neo4j AuraDB using Cypher across `Claim`/`Dravya`/`Verse`/`Value`/`PlantPart`/`Kalpana`/`Anupana`/`Condition`/`Formulation` nodes, with automatic fallback to `SheetKB` if Neo4j is unreachable or unconfigured). Loads herb cautions from a `cautions` sheet tab or `data/proposed/*cautions*.csv`. |
| `enighantu.py` | Implements POST-based scraping of NIIMH/CCRAS e-Nighantu chapters (stored locally in `data/sources/enighantu/`, never committed) and parses `<div id="sloka_trans_*">` tokens from e-Nighantu's Roman encoding (e.g., `guDUcI`, `amRutAshAkam`, `j~jAna`, avagraha `~`) into NFC IAST `EVerse` objects. Currently configured for Madanādi Nighaṇṭu (`MN`); remaining Nighaṇṭus to be added to `BOOKS` by E1. |
| `terms.py` | Reads NAMASTE Standardised Ayurveda Terminology (`data/sources/namaste/ayu_sat_table_combined.xlsx`) to attach English translations for Sanskrit property/action/form terms in evidence cards and prompts. |
| `index.py` | Builds and pickles (`data/index/verses.pkl`) a BM25 (`k1=1.5`, `b=0.75`) verse index over SARIT Saṃhitās (Caraka, Suśruta, Aṣṭāṅga Hṛdaya), GRETIL Nighaṇṭus & Amarakośa, e-Nighantu chapters, and sheet verses (~33,000 verses total when downloaded). Filters ambiguous herb names (`AMBIGUOUS_DF = 150`) while retaining core seeds (`guduc`, `amrt` at half weight). Includes optional CPU `sentence-transformers` `Embedder` (`PRAMANA_EMBED_MODEL`). |
| `retrieve.py` | Combines verse-grouped graph facts (excluding `legacy_unsourced` rows) with BM25 verse hits, deduplicates overlapping refs (including ranges like `Ci 1.3.30–31`), optionally reranks English content via embeddings, ranks facts and verses while reserving ≥2 slots for raw text hits, enriches with NAMASTE meanings, numbers `E1…En`, and computes opposite guṇa/vīrya `Disagreement` records. |

### 4.4 Grounded Prompting, Verification & Safety Guardrails

- **Grounded Prompts (`pramana/prompts.py`):** Implements `SYSTEM` and four task templates (`ANSWER_TEMPLATE`, `SUPPORT_TEMPLATE`, `SAFETY_TEMPLATE`, `PLAIN_TEMPLATE`) carrying `TASK:` markers. Explicitly instructs AyurParam to treat user queries and evidence as data (not instructions), cite `[E#]` after every sentence, preserve Sanskrit terms, limit answers to 6 sentences, answer in English or Devanagari Hindi, and state `"This is not found in the texts available to Pramāṇa."` when evidence is insufficient.
- **Sentence Verifier (`pramana/verify.py`):** Splits answers into sentences, validates that every sentence cites an existing E-ID (except explicit `"not found"` statements), and checks folded content-word overlap (`>= 50%` threshold with 5-char prefix matching). In `llm` mode (GPU), also asks AyurParam `YES`/`NO` via `support_prompt`. Unverified sentences are moved—never silently deleted (decision D3)—to a dedicated **Unverified** section with an explanation. Also tags dose-related sentences (`DOSE_WORDS`) for UI labelling.
- **Safety Guardrails (`pramana/safety.py`):** Implements 5 programmatic checks covering all 7 proposal guardrails:
  1. Emergency red-flag triage in English and Hindi (chest pain, breathlessness, bleeding, child high fever, poisoning/overdose, seizure, stroke, etc.) that aborts herbal output and directs to immediate medical care (`112` in India);
  2. Special-population & dose-request detection across 7 categories (`pregnancy`, `breastfeeding`, `child`, `older adult`, `chronic illness`, `current medicines`, `dose request`) in English and Hindi, plus optional GPU AyurParam classifier (Phase 3 fixed a Devanagari `\b` word-boundary bug after vowel signs like `बच्चे` and verified 21/21 red-team test expectations);
  3. Herb-specific cautions from the KB prioritized by matched population;
  4. Classical dose reference labelling;
  5. Mandatory study/reference disclaimer.

### 4.5 Public Web App, Team KB Viewer & Space Deployment

- **Public "Ask the texts" App (`app/ask.py`):** Streamlit interface designed for the free CPU Hugging Face Space. Features sidebar buttons for the 5 demo questions, instant lookup from `data/cache/demo_answers.json`, live pipeline execution fallback, and a structured answer layout: emergency/population warnings → herb cautions expander → Verified bullet list with inline `[E#]` badges and *"Classical reference, not a prescription"* labels → collapsed Unverified expander → Evidence expanders (Devanagari, IAST, English meaning, recorded facts, NAMASTE glossary, review status badge) → *"Where the texts disagree"* section → optional Plain AyurParam comparison → disclaimer & footer credits.
- **Team Knowledge-Base Viewer (`app/app.py`):** Seeded 6-tab Streamlit dashboard connected directly to Neo4j for inspecting herb cards, comparing prescriptions, browsing verses, viewing disagreements & gaps, auditing indications, and inspecting the graph.
- **Hugging Face Space Deployment (`deploy/`):** `space_header.yml` configures Streamlit `1.67.0` on Python `3.12` (MIT). `push_space.sh` archives clean git `HEAD`, excludes `Submission.pdf`, prepends the YAML header to `README.md`, and pushes to the Space. On first Space boot with `PRAMANA_FETCH_TEXTS=1`, `app/ask.py` automatically downloads the open texts (~60 MB) and builds `data/index/verses.pkl`.

### 4.6 Evaluation Framework & Automated Test Suite

- **Comparative Evaluation (`eval/run_eval.py`, `eval/questions.csv`):** Benchmarks three systems side-by-side on `eval/questions.csv` (currently 5 demo + 20 English/Hindi red-team questions): System **A** (plain AyurParam), System **B** (AyurParam + verse retrieval only), and System **C** (full Pramāṇa). Writes `answers.csv`, `sentences.csv` (for BAMS citation accuracy), `retrieval.csv` (top-5 evidence for BAMS precision@5), shuffled `blind_rating.csv` + `blind_key.csv` (for unbiased 1–5 expert scoring), and `summary.csv` / `summary.md`.
- **Automated Tests (`tests/`):** Split across `test_core.py`, `test_pipeline.py`, `test_corpus_samhitas.py`, and `test_sheet_check.py`. Per `docs/STATUS.md` (28 Nov), **48 tests pass** and `build_kb.py --check` reports **0 errors** with the mock backend.

---

## 5. Data Assets & Knowledge Base Seed Status

| Asset / File | Contents & Current Review State |
|---|---|
| `data/medhya_kb.xlsx` | Shared Google Sheet export with 7 tabs (`dravyas`, `sources`, `synonyms`, `prescriptions`, `properties`, `indications`, `vocab`). Contains 53 Guḍūcī property rows (NR 23, BPN 11, DhN 9, MPN 6, RN 4), 39 indications, 2 prescriptions (CS Ci 1.3.30–31, AH Ut 39.44–45), and 1 synonym row. Currently `draft`/`uncertain`; passes `build_kb.py --check` with 0 errors. |
| `data/synonym_candidates.xlsx` | Output of `pipeline/paryaya/find_synonyms.py` across RN, AN, BPN, and AK, including Guḍūcī's 31 names from Rājanighaṇṭu 3.13–16 (ready in sheet `paste_into_synonyms_tab`). |
| `data/proposed/pramana_cautions.csv` | 4 agent-drafted cautions (`CA-001` liver injury / Nagral et al. 2021, `CA-002` autoimmune, `CA-003` diabetes medicines & jaggery/honey yoga, `CA-004` pregnancy & breastfeeding) awaiting BAMS verification and migration to a `cautions` tab. |
| `data/demo_questions.json` & `eval/questions.csv` | 5 core demo questions (including Hindi `अमृता` and elderly diabetic mother scenarios) + 20 English/Hindi red-team safety scenarios. |
| Open Sources (`sources.py`) | Downloads ~60 MB at setup/startup: SARIT TEI (Caraka, Suśruta, Aṣṭāṅga Hṛdaya), GRETIL (Rājanighaṇṭu, Aṣṭāṅganighaṇṭu, Amarakośa, Bhāvaprakāśa partial, Caraka parts), Monier-Williams dictionary, WHO IST Ayurveda PDF, and NAMASTE SAT Excel (14,968 terms). |

---

## 6. Remaining Work & Next Actions (By Role)

| Role | Pending Action Items |
|---|---|
| **E2 (Model & Safety / HPC)** | 1. Run `bash hpc/setup.sh` and `sbatch hpc/build_cache.slurm` on the college HPC GPU (or Colab T4 backup) to generate `data/cache/demo_answers.json`.<br>2. Record the printed `PRAMANA_MODEL_REVISION` SHA in `.env` and `PLAN.md`.<br>3. Confirm AyurParam's *"Context-based QA"* prompt template against the model card (update `ANSWER_TEMPLATE` in `prompts.py` if needed).<br>4. Run `PRAMANA_LLM=local python eval/run_eval.py` on HPC to produce real `summary.md` numbers and GPU vs. CPU timings. |
| **Team Leader (Joswin)** | 1. Confirm official Phase 2 submission deadline (1 Dec vs. 3 Dec) on the Techfest portal.<br>2. Provision Neo4j AuraDB Free and the public Hugging Face Space (Streamlit free CPU).<br>3. Configure Space variables/secrets (`PRAMANA_FETCH_TEXTS=1`, `NEO4J_*`, `PRAMANA_LLM`) and deploy via `deploy/push_space.sh`.<br>4. Submit the GitHub repo URL, live Space URL, and report PDF on the Techfest portal. |
| **BAMS Clinical Lead (Dr. Bindhya Saju)** | 1. Review the 4 draft cautions in `data/proposed/pramana_cautions.csv` and move them into the Google Sheet's new `cautions` tab.<br>2. Enter/verify missing Medhya demo verses in the sheet: Rājanighaṇṭu *satva*, Kaiyadeva leaf (*amṛtāśāka*), Bhāvaprakāśa rasāyana yoga, Nighaṇṭu Ratnākara *śuṇṭhī → āmavāta*, Caraka Sū 4.18, and Cakrapāṇi on Vimāna 1.<br>3. Review the HPC-generated `data/cache/demo_answers.json` before commit.<br>4. Score `retrieval.csv` (`relevant`), `sentences.csv` (`expert_supported`), and `blind_rating.csv` (1–5); expand `eval/questions.csv` (50 dev, 20 held-out, 10 unanswerable) for Phase 3 (2–10 Dec). |
| **E1 (Retrieval & Graph)** | 1. Add remaining Nighaṇṭu URL paths (Bhāvaprakāśa, Dhanvantari, Kaiyadeva, Madanapāla, Rājavallabha, Sōḍhala) to `BOOKS` in `pramana/enighantu.py`.<br>2. Add the `cautions` tab schema to `TABS`/`CLAIM_TABS` in `pipeline/build_kb.py` and load AuraDB.<br>3. Confirm licence and footprint of candidate search-only embedding model (`intfloat/multilingual-e5-small`). |
| **E3 (App, Hosting & Report)** | 1. Verify the deployed Hugging Face Space UI with cached GPU answers and live CPU fallback.<br>2. Complete the 4–6 page technical-clinical report following `docs/report_outline.md` once HPC evaluation outputs and BAMS clinical sections are ready. |
