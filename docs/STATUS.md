# Status: what is built, what is needed, what is left

Updated 28 Nov 2026. Code on branch `feat/pramana-core` (merge into `main` after review, PLAN §8).

## Progress estimate (whole project, up to the finale)

| Part | Share of the project | Done | What is missing |
|---|---|---|---|
| Code: pipeline, safety, verifier, app, HPC/Colab, evaluation and analysis, CI | 25% | ~90% | tuning after the first real AyurParam run |
| Data: facts, verses and cautions entered and reviewed | 15% | ~25% | BAMS entry and review (PLAN §4) |
| AyurParam really run (cache, timings, prompt format) | 10% | 0% | HPC or Colab run |
| Hosting: Space + AuraDB | 5% | ~40% (scripts ready, CI green) | accounts, secrets, first deploy |
| Evaluation: questions, runs, judging, numbers | 15% | ~45% (tools, 55 questions incl. 30 drafts) | GPU run, BAMS judging, held-out set |
| Phase 2 report | 10% | ~45% (`docs/report_draft.md`: sections 1–3, 5, 8 drafted) | clinical section, numbers, screenshots, team check |
| Finale: fixes, video, slides, rehearsal | 20% | ~15% (demo script, slides outline, backup plan) | everything after the numbers |
| **Whole project** (weighted) | 100% | **about 43%** | the rest needs the GPU run, BAMS review and the accounts; more code alone would not move it much |

## Built and tested (54 tests pass on Windows and in GitHub CI, sheet check 0 errors)

| Phase (PLAN §5) | Done |
|---|---|
| **27 Nov set-up** | `pramana/` package; settings from `.env`; AyurParam backends `mock` / `local` / `remote`; HTTP worker for the HPC GPU (token-protected); answer cache; HPC scripts (`hpc/`: set-up, SLURM jobs, SSH tunnel); GPU requirements |
| **28 Nov pieces** | herb names in any script (Giloy, अमृता, amrta → Guḍūcī); memory words → Medhya vocabulary; facts from AuraDB or straight from the sheet; verse index over ~33,000 verses (SARIT Caraka, Suśruta, Aṣṭāṅga Hṛdaya; GRETIL Nighaṇṭus, Amarakośa; sheet verses; e-Nighantu); e-Nighantu fetcher and parser; grounded-answer prompt; verifier (Verified / Unverified); safety guardrails (emergency, special populations in English + Hindi, cautions, no personal dose, disclaimer); the public **Ask the texts** page (`app/ask.py`) |
| **28 Nov, later** | Cakrapāṇi's Āyurvedadīpikā (SARIT) in the index (6,049 passages): demo 3 now gets the commentary on Vimāna 1.10 (*ekasyaiva hi dravyasya kalpanāviśeṣeṇa guṇāntarāṇi bhavanti*) as evidence; declined Sanskrit forms are found from their stem; `build_kb.py` checks and loads a `cautions` tab when the sheet has one; Colab notebook (`notebooks/colab_gpu.ipynb`) as GPU backup |
| **28 Nov, evening** | CI on GitHub (sheet check + tests on every push); Hindi warnings, emergency message and disclaimer for Hindi questions; evaluation analysis (`eval/analyse.py`: precision@5, citation accuracy, blind ratings, not-found rate, warning rate, synonym gain); 20 dev + 10 unanswerable draft questions; finale plan (`docs/finale.md`: 5-minute demo script, slides outline, offline backup); report draft (`docs/report_draft.md`); guardrail 4: vehicle / season questions get the cited rule or "the evidence found gives none" |
| **29 Nov (partly)** | evaluation runner for systems A/B/C (`eval/run_eval.py`) with 5 demo + 20 red-team questions; blind rating and judging sheets; Space deployment script (`deploy/`); report outline (`docs/report_outline.md`) |

Checked with the mock backend: all 5 demo questions run end to end; the red-team set gets the right warning every
time (21/21 with an expected warning); the page shows warnings, cited answer, evidence, disagreements, disclaimer.

## Not done yet: needs a person, an account or the GPU

| Who | What | How |
|---|---|---|
| **E2 (HPC)** | Run AyurParam for real | `bash hpc/setup.sh`, then `sbatch hpc/build_cache.slurm`; write the printed revision into `.env` and PLAN; bring back `data/cache/demo_answers.json` |
| **E2** | Check AyurParam's prompt format | model card "Context-based QA"; if different, change only `ANSWER_TEMPLATE` in `pramana/prompts.py` |
| **E2** | First real numbers | `PRAMANA_LLM=local python eval/run_eval.py` on the HPC → `eval/results/…/summary.md` |
| **Team leader** | Space + AuraDB | `deploy/README.md`; secrets only in the Space settings |
| **BAMS lead** | Check the 4 draft cautions | `data/proposed/pramana_cautions.csv` → into a `cautions` tab of the Google Sheet |
| **BAMS lead** | Medhya facts for the demo | Rājanighaṇṭu satva, Kaiyadeva leaf, Bhāvaprakāśa yoga, NR śuṇṭhī → āmavāta, Caraka Sū 4.18, Cakrapāṇi on Vi 1 (PLAN §4). Today the sheet has no verse for these, so demo 1–3 answers are thinner than planned |
| **BAMS lead** | Judge retrieval and answers | `retrieval.csv` (`relevant`), `sentences.csv` (`expert_supported`), `blind_rating.csv` (`rating`) |
| **BAMS + team** | Questions | edit the 30 `draft by agent` rows in `eval/questions.csv`; add ~30 more dev; an outside BAMS scholar writes ~20 `heldout` |
| **Hindi speaker** | Check the Hindi warning texts | `HINDI` in `pramana/safety.py` |
| **E2** | "Not found" on unanswerable questions | after the first real run, check `not found correct` in `report_tables.md`; if low, tighten the prompt rule 2 |
| **E1** | e-Nighantu book paths | `BOOKS` in `pramana/enighantu.py` has only Madanādi (the site's start page); add the other books from the site menu |
| **BAMS lead** | English meaning for the commentary passages used in demo 3 | AyurParam reads English better than Sanskrit; add the meaning of CS-AD Vi 1.10 as a sheet row so it shows as a fact with translation |
| **Team leader** | Create the `cautions` tab in the Google Sheet | columns as in `data/proposed/pramana_cautions.csv`; `build_kb.py` already checks and loads it |
| **After merging** | Colab notebook clones `feat/pramana-core` | change `-b feat/pramana-core` to `main` |
| **E3** | Report | `docs/report_outline.md` |

## Requirements

- Python 3.12. `pip install -r requirements.txt` (laptop, mock backend, the app).
- GPU/HPC: also `pip install -r requirements-gpu.txt` (torch, transformers …).
- Texts: `python -m pipeline.paryaya.sources` (~60 MB, not in git). On Windows, if it fails with a certificate
  error, run it from PowerShell or install `truststore` (already in requirements).
- Index: `python -m pramana.index build`.

## Secrets: never in git or in chat

No API key is needed to run the prototype with the mock backend. **AyurParam is gated**: whoever downloads it
accepts BharatGen's access form on the model page with their own Hugging Face login and uses their own read token
(`huggingface-cli login`); each person uses their own, nobody shares it. The only secrets so far:
- **AuraDB** URI and password (once created) → each person's `.env`, and the Space's secrets.
- **Hugging Face write token** → only on the machine that runs `deploy/push_space.sh`.
- **Worker token** → printed by `hpc/worker.slurm` for each session.

Share them one-to-one (not in the group chat, not in the repo). `.env` is in `.gitignore`.
