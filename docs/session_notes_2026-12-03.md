# Session notes: 2–3 Dec 2026 (HPC GPU + integration phases 1–3)

Working notes so the work can be resumed. Nothing below is committed yet: the code changes are uncommitted in this
working copy (`git status` lists them). Plan: `C:\Users\joswi\.claude\plans\pasted-content-id-bba5-yes-looking-atomic-biscuit.md`.

## 1. HPC (IIIT Kottayam, browser portal, user `joswinm`)
| Item | Where / value |
|---|---|
| GPU | NVIDIA H100 PCIe **MIG 2g.20gb** (21 GB), shared with other users: free memory varied 1.4–12 GB during the day |
| `nvidia-smi` | Fails (NVML Unknown Error); harmless for compute. CUDA works (bf16 matmul 153.9 TFLOP/s) |
| Python env | `~/.local/bin/uv`, Python 3.11.18, venv `~/ayur/.venv` (torch 2.6.0+cu124, transformers 4.57.6, requirements.txt). System Python 3.8 untouched; no sudo used; `~/.bashrc` untouched |
| Model | `~/models/AyurParam`, revision `b98a2c78ac3c2560c4f88fe5fbb0d95912309d7d` (11 GB, fp32 on disk; 5.75 GB on GPU in bf16). Gated model: access granted, HF read token saved in `~/.cache/huggingface` |
| Smoke test | `~/ayur/ayur_test.py`, output `~/ayur/test1.log` |
| Repo copy | `~/Pramana` (tarball of `main` + the patched files listed in §3, applied by base64 transfer); `.env` = local backend, `PRAMANA_MODEL_PATH=/home/joswinm/models/AyurParam`, Neo4j off |
| Texts / index | `~/Pramana/data/sources/`, index of 39,045 verses |
| Backups | `~/pramana_backup_before_phase2/`, `~/backup_before_phase3/` (pramana/, pipeline/, llm_before_lean.py) |
| Logs | `~/Pramana/logs/`: `step3.log`, `step4_pipeline.log`, `phase2_demo.log`, `phase2_variants.log`, `phase2_final.log` (last run, may still have been running) |

How to run on the HPC: `cd ~/Pramana && ~/ayur/.venv/bin/python -m pramana.pipeline "question"`.
Transferring code (no git, no `patch`): tar.gz → base64 → typed in pieces of ≤4,000 characters, each checked with md5.

## 2. Findings on the real model
- **KV cache:** AyurParam's own model code fails with the KV cache on transformers 4.57 (`'NoneType' object has no attribute 'shape'`).
- **Memory:** `generate(use_cache=False)` builds full-vocabulary fp32 logits at every step and ran out of memory on the shared slice. With NVML broken, the out-of-memory error shows up as `NVML_SUCCESS == r INTERNAL ASSERT FAILED`. Fixed by `LocalLLM._greedy_no_cache` (last-position logits only; same tokens, checked by a test on the HPC); peak about 6.5 GB.
- **No citations:** AyurParam does not write `[E#]` tags under any prompt tried.
  - Rules inside `<context>`: ignored.
  - Format example sentence: copied word for word.
  - Reminder after the question: it copied the evidence block back.
  - Decision (user): the verifier matches untagged sentences to evidence (`cited_by="verifier"`, at least 50% word overlap and 2+ shared words), labelled in the UI.
- **Long evidence hurts:** with the full evidence block (~1,560 tokens, including Sanskrit) it invents doses and references. The verifier rejected all of them (0 verified on the first 2 demos). A short English-only evidence block gave faithful answers in an earlier test.
- **Speed:** 50–160 s per answer on the shared slice without the KV cache, against the 5 s target in PLAN.

## 3. Code changes (uncommitted)
- **Phase 1 (Streamlit):**
  - Deleted `app/ask.py`; streamlit and pyvis moved to `requirements-viewer.txt`; `app/app.py` kept.
  - Verse hits get Devanagari (`retrieve.py`); review-badge legend in the web footer.
  - Docs no longer point to `ask.py`.
- **Phase 2 (citations):**
  - `prompts.py`: new answer prompt (rules after the question, ≤4 sentences, no example).
  - `config.py`: `max_new_tokens` 200.
  - `verify.py`:
    - accepts the citation forms `[E1-E3]`, `(E1)` and `[E1; E2]`;
    - matches sources for untagged sentences;
    - drops repeated sentences.
  - `schema.Sentence.cited_by`.
  - `llm.py`: lean no-cache loop and logging.
  - Web: `*` mark and a note for verifier-matched sources.
  - Tests: `tests/test_citations.py`, `tests/test_lean_generate.py`.
- **Phase 3 (Neo4j):**
  - `build_kb.py`: `v.source_id`, claim `source_id`/`verse_ref`, reads `.env`, `NEO4J_USERNAME`, relationship counts.
  - `graph.py`:
    - `Neo4jKB` reads the source via `IN_TEXT`, synonym names, id columns and cautions;
    - `get_kb()` with `PRAMANA_KB=auto|neo4j|sheet` and `KB_STATUS`.
  - `Answer.facts_backend`; `/api/meta` and `/api/health` report `facts`; web chip and footer.
  - `app/app.py`: shared settings, Cautions tab.
  - `.env.example`: `PRAMANA_KB`.
  - Tests: `tests/test_graph.py` (12), `tests/test_neo4j_live.py` (needs `NEO4J_TEST_URI`).
- **State at the end:** 92 passed, 6 skipped; `build_kb.py --check` 0 errors; `npm run build` OK.

## 4. Next steps
1. **Phase 2 follow-up (proposed, not yet approved):** compact English-only evidence for AyurParam (top 5, ~350 characters, no Sanskrit), then rerun the 5 demo questions on the HPC.
2. **Phase 4 (needs the team leader):** create AuraDB Free and put `NEO4J_URI`/`NEO4J_USER`/`NEO4J_PASSWORD` in `.env`. Then load it, run the live test, check that answers show "Facts: Neo4j", and go through the viewer tabs.
3. **Phases 5–7:** demo cache + Space, real-model evaluation (A/B/C), tidy-up and STATUS.md.
4. **Manual:**
   - BAMS review: the 4 cautions, the cached answers, 10 NIIMH questions, 30 draft questions.
   - Ask the HPC admin about SSH access and the memory others use on the slice.
   - Decide whether to commit and push this work.

## 5. Update 4 Dec 2026: compact evidence (Phase 2 follow-up), done locally
- New setting `PRAMANA_EVIDENCE=compact|full` (default **compact**), plus `PRAMANA_COMPACT_K=5` and `PRAMANA_COMPACT_CHARS=350`.
  - Compact retrieves k=5, so the retriever's fact/verse mix is kept.
  - English only, at most 350 chars per item.
  - An item with no English (Cakrapāṇi's commentary) shows a 200-char Sanskrit snippet instead of an empty line.
  - `budget.style` records the mode.
- Files: `prompts.py`, `config.py`, `pipeline.py`, `eval/run_eval.py`, `.env.example`, `tests/test_budget.py` (+3 tests).
- Demo prompts are now ~760–810 tokens (estimated), down from ~1,560. Tests: 95 passed, 6 skipped; sheet check 0 errors.
- Next: copy `prompts.py`, `config.py` and `pipeline.py` to the HPC, then rerun the 5 demo questions.

## 6. HPC rerun with compact evidence (4 Dec 2026, `~/Pramana/logs/phase2_compact.log`)
| Demo | Time | Prompt | Verified / unverified | Notes |
|---|---|---|---|---|
| 1 Which form for memory | 11 s | 980 | 1 / 0 | "The form … is svarasa." Correct |
| 2 Āmavāta vs Medhya | 21 s | 914 | 0 / 2 | invented reasons ("digest āma, pacify vāta"); rejected correctly |
| 3 Why juice not powder | 7 s | 983 | 3 / 0 → **1 / 2** after the guard | "only when taken as juice" and "powdering would not be effective" are not in the source |
| 4 70-year-old + diabetes | 62 s | 918 | 4 / 0 → **0 / 4** after the guard | the model copied the evidence list back instead of answering |
| 5 Hindi (अमृता के गुण) | 12 s | 887 | 0 / 5 | the overlap verifier cannot match a Hindi answer to English/IAST evidence |
- Total: 8 verified / 7 unverified, against 3 / 27 with full evidence on 3 Dec. Peak GPU 6.0–6.1 GB. Answers are 2–8× faster (7–62 s, was 49–160 s).
- Verifier fixes (`verify.py`, local; not yet copied to the HPC):
  - A sentence that adds a negation or restriction (not, only, never, avoid…) that its source lacks is now Unverified.
  - A copied evidence line ("| English:", "Facts:") is now Unverified, labelled "copies the evidence list instead of answering".
  - New tests in `tests/test_citations.py`.
- After the fixes, replaying the same answers locally gives about 2 sentences verified.
- Open questions:
  - Hindi answers can't be verified. Options: answer in English and translate the verified sentences, or a Hindi-English word list.
  - Demo 4: the model echoes the evidence for safety questions. The safety cautions still come from `safety.py`.
- Tests: 98 passed, 6 skipped; sheet check 0 errors.
