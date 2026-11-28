# Status: what is built, what is needed, what is left

Updated 28 Nov 2026. Code on branch `feat/pramana-core` (merge into `main` after review, PLAN §8).

## Built and tested (48 tests pass, sheet check 0 errors)

| Phase (PLAN §5) | Done |
|---|---|
| **27 Nov set-up** | `pramana/` package; settings from `.env`; AyurParam backends `mock` / `local` / `remote`; HTTP worker for the HPC GPU (token-protected); answer cache; HPC scripts (`hpc/`: set-up, SLURM jobs, SSH tunnel); GPU requirements |
| **28 Nov pieces** | herb names in any script (Giloy, अमृता, amrta → Guḍūcī); memory words → Medhya vocabulary; facts from AuraDB or straight from the sheet; verse index over ~33,000 verses (SARIT Caraka, Suśruta, Aṣṭāṅga Hṛdaya; GRETIL Nighaṇṭus, Amarakośa; sheet verses; e-Nighantu); e-Nighantu fetcher and parser; grounded-answer prompt; verifier (Verified / Unverified); safety guardrails (emergency, special populations in English + Hindi, cautions, no personal dose, disclaimer); the public **Ask the texts** page (`app/ask.py`) |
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
| **BAMS + team** | ~50 dev, ~20 held-out, ~10 unanswerable questions | add rows to `eval/questions.csv` (sets `dev`, `heldout`, `unanswerable`) |
| **E1** | e-Nighantu book paths | `BOOKS` in `pramana/enighantu.py` has only Madanādi (the site's start page); add the other books from the site menu |
| **E1** | `cautions` tab in `build_kb.py` | add to `TABS` once the tab exists in the sheet |
| **E3** | Report | `docs/report_outline.md` |

## Requirements

- Python 3.12. `pip install -r requirements.txt` (laptop, mock backend, the app).
- GPU/HPC: also `pip install -r requirements-gpu.txt` (torch, transformers …).
- Texts: `python -m pipeline.paryaya.sources` (~60 MB, not in git). On Windows, if it fails with a certificate
  error, run it from PowerShell or install `truststore` (already in requirements).
- Index: `python -m pramana.index build`.

## Secrets: never in git or in chat

No API key is needed to run the prototype with the mock backend, or to download AyurParam (public model; if the
model page asks you to accept terms, `huggingface-cli login` on the HPC). The only secrets so far:
- **AuraDB** URI and password (once created) → each person's `.env`, and the Space's secrets.
- **Hugging Face write token** → only on the machine that runs `deploy/push_space.sh`.
- **Worker token** → printed by `hpc/worker.slurm` for each session.

Share them one-to-one (not in the group chat, not in the repo). `.env` is in `.gitignore`.
