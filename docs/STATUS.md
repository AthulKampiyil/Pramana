# Status: what works, what is only coded, what is left

Updated 10 Dec 2026. Branch: `review-fixes` (not merged yet). What changed and the demo plan: [`changes.md`](../changes.md).

Three honest labels are used below:
- **Demonstrated**: run for real (real AyurParam on a GPU, or the real database), with the result recorded.
- **Not verified**: the code exists and passes the tests with the mock backend, but it has not been run for real.
- **Not connected**: needs an account, a credential or a person before it can run at all.

Checks on 10 Dec (Linux laptop): 211 tests passed, 5 skipped; `build_kb.py --check` 0 errors; `npm run build` OK;
`oxlint` 1 old warning (set-state-in-effect in `App.tsx`).

## Tracker

| Part | State | Evidence / what is missing |
|---|---|---|
| AyurParam on a 6 GB laptop GPU | **Demonstrated** (10 Dec, RTX 3050) | `PRAMANA_VOCAB_ON_CPU=1`: layers on the GPU in bf16, vocabulary layers on the CPU; peak ~4 GB; 6–26 s per answer; `transformers==4.53.1` |
| AyurParam on the HPC GPU | **Demonstrated** (7 Dec) | H100 MIG slice; now only the backup, because access is unreliable |
| One prompt per passage (`PRAMANA_ANSWER_MODE=passages`) | **Demonstrated** (55 questions) | cited 94%, verified 27% (old one-prompt design on the same laptop: 26% / 4%) |
| Streaming answers (`/api/ask/stream`) | **Demonstrated** (10 Dec, live AyurParam) | evidence and warnings appear at once; each sentence appears as soon as it is written and checked |
| Why a sentence is (un)verified; matching words highlighted | **Demonstrated** (10 Dec) | `verify.py` gives a plain reason, the matching evidence words and the missing words; the app shows them |
| Safety guardrails | **Demonstrated** (55 questions) | red-team 20/20; emergencies 4/4 with no false alarms; 0 personal doses (plain AyurParam: 10 of 55) |
| Facts from Neo4j (AuraDB) | **Demonstrated** (9 Dec) | 260 claims, 15 verses, 9 herbs; without a password the app reads the sheet |
| Demo answer cache | **Built** (10 Dec, laptop), **not reviewed** | `data/cache/demo_answers.json` + `demo_answers_review.xlsx` for the BAMS teammate; commit only after review |
| BAMS blind rating | **Not done** (person) | `eval/results/20261210-bams-rating/Pramana_BAMS_blind_rating.docx`: 51 answers (17 questions x 3 systems) |
| Public link (Render Free) | **Not connected** | tested in Docker with Render's limits (512 MB, 0.1 CPU): peak 192 MB; the team leader creates the service (`deploy/README.md`) |
| Hugging Face Space | **Dropped** | free accounts can no longer create Docker Spaces |
| Hindi answers | **Run on the real model** | written and checked in English, then translated; a Hindi speaker should check the translations |
| CI | **Demonstrated** | GitHub Actions: sheet check, tests, web build, lint, Docker build |

## Next steps, in order

| Who | What |
|---|---|
| BAMS teammate | Rate the 51 answers in the blind-rating docx; review `demo_answers_review.xlsx` |
| Team leader | Type the ratings into `blind_rating.csv`, run `eval/analyse.py`; commit the reviewed cache; merge `review-fixes` |
| Team leader | Create the Render service from `render.yaml` and test the link |
| Friend (RTX 4050 laptop) | Set up the live demo (`changes.md` §4) and time the 5 demo questions |
| Everyone | Rehearse `docs/finale.md`; record the backup video |
| Hindi speaker | Check the Hindi translations |

## Requirements

- Python 3.12. `pip install -r requirements.txt` (laptop, mock backend, the app). Viewer: `requirements-viewer.txt`.
- GPU/HPC: also `pip install -r requirements-gpu.txt` (torch, transformers …).
- Texts: `python -m pipeline.paryaya.sources` (~60 MB, not in git). Index: `python -m pramana.index build`.

## Secrets: never in git or in chat

**AyurParam is gated**: whoever downloads it accepts BharatGen's access form with their own Hugging Face login and
uses their own read token. The secrets are the AuraDB URI and password (each person's `.env` and the Render dashboard)
and the worker token (printed by `hpc/worker.slurm` each session, or set by you for the laptop worker). Share them one-to-one, never in the group chat or the repo. `.env` is in `.gitignore`.
