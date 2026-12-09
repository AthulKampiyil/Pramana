# Status: what works, what is only coded, what is left

Updated 6 Dec 2026. Branch: `main` holds all work (3 Dec; 4 Dec compact evidence and stricter verifier; 6 Dec warm-up,
tidy-up and Hindi via English). The feature branches were merged and deleted on 6 Dec.
Detailed notes: `docs/session_notes_2026-12-03.md`.

Three honest labels are used below:
- **Demonstrated**: run for real (real AyurParam on the HPC, or the real database), with the result recorded.
- **Not verified**: the code exists and passes the tests with the mock backend, but it has not been run for real.
- **Not connected**: needs an account, a credential or a person before it can run at all.

Checks on 6 Dec (Windows laptop, mock backend): 102 tests passed, 6 skipped (they need the downloaded texts or a live
database); `build_kb.py --check` 0 errors; `npm run build` and `oxlint` OK.

## Tracker

| Part | State | Evidence / what is missing |
|---|---|---|
| AyurParam runs on the HPC GPU | **Demonstrated** | H100 MIG 2g.20gb slice; revision `b98a2c78…` (pinned in `.env.example`); peak about 6 GB in bf16 |
| Grounded answers with compact evidence | **Demonstrated** (5 demos) | 4 Dec: 8 verified / 7 unverified sentences, against 3 / 27 with the full evidence; 7–62 s per answer |
| Verifier negation and echo guards | **Not verified** on the HPC | in `verify.py` and tested locally; replaying the 4 Dec answers gives about 2 verified sentences. Copy `verify.py` to the HPC |
| AyurParam writing `[E#]` tags itself | **Does not happen** | no prompt tried made it cite; the verifier matches sources instead (labelled `*` in the app) |
| Hindi answers | **Run on the real model** (7 Dec, 3 questions) | AyurParam answers in English, the verifier checks the English, then each sentence is translated (`pramana/translate.py`, `PRAMANA_HINDI=translate`); the checked English is shown under each Hindi sentence. First HPC run: every translation came back empty, because `llm.format_ayurparam` wrapped the translate prompt's own `<user> … <assistant>` turn twice; fixed with a test. After the fix: 2 of 6 sentences shown in Hindi, 1 blocked (added a negation), 3 left in English (the English was a copied evidence line). 0 of 6 sentences verified. A Hindi speaker must still check the translations |
| Safety guardrails (emergency, special groups, no personal dose, cautions) | **Not verified** on the real model | from `safety.py`, independent of the model; 21/21 red-team warnings with the mock backend |
| Start-up warm-up (index, facts, retriever caches) | **Not verified** on the HPC | removes the cold first-question cost (about 3 s on the laptop; 6.8 s of retrieval on the HPC). The API warms in the background at start-up; `/api/health` reports `ready` |
| Facts from Neo4j (AuraDB) | **Demonstrated** (9 Dec) | AuraDB Free loaded with `build_kb.py` (260 claims, 15 verses, 9 herbs); `tests/test_neo4j_live.py` 5/5 passed; the app reports `facts_backend: neo4j`. New AuraDB instances use the instance ID as both `NEO4J_USERNAME` and `NEO4J_DATABASE`, not `neo4j`. On Windows, if Python reports "self-signed certificate in certificate chain", open the database once from a browser or PowerShell so Windows fetches the root certificate. The Space still needs the same secrets |
| Demo answer cache (`data/cache/demo_answers.json`) | **Built on the HPC** (7 Dec), not reviewed | `python -m pramana.cache build` on the GPU; still on the HPC: get it off, BAMS review before commit |
| Public Hugging Face Space | **Not connected** | needs the Space, `huggingface-cli login` and its secrets; then `deploy/push_space.sh` |
| Evaluation A/B/C on the real model | **Run** (7 Dec, 55 questions x 3 systems, no failures), not judged | verified share A 0.0 / B 0.04 / C 0.10; cited share 0 / 0.28 / 0.49; warning rate C 1.0; mean 3.4 / 15.3 / 25.3 s per answer. Files on the HPC in `eval/results/20261207-1018-local/`. A first run lost all of system A to a GPU out-of-memory crash; `run_eval.py` now retries after out-of-memory, lists failures in `failed.csv` and saves after each system. Next: BAMS scoring, then `eval/analyse.py` |
| BAMS judging and questions | **Not done** (people) | 4 cautions, cached answers, 30 draft questions, 20 held-out questions, scoring the evaluation CSVs |
| Speed target (5 s) | **Not met** | 7–62 s per answer: AyurParam's own code fails with the KV cache on transformers 4.57, so generation runs without it |
| CI | **Demonstrated** | GitHub Actions: sheet check, tests, web type-check, build and (from this branch) `oxlint` |

## Next steps, in order

| Who | What |
|---|---|
| Hindi speaker | Check the Hindi translations from the 7 Dec HPC run and the fixed "not found" wording in `translate.py` |
| HPC (team leader + agent) | Copy `verify.py`, `pipeline.py`, `cache.py`, `api.py` to `~/Pramana`; build the demo cache; get the file off the HPC (portal download or a push with your own token) |
| BAMS lead | Review the cached answers, then the evaluation CSVs |
| Team leader | Create the HF Space and set its secrets; the agent deploys and tests the public link (Phase 5) |
| HPC | Evaluation run on the real model (Phase 6) |
| HPC admin (ask) | SLURM partition and account names (placeholders in `hpc/*.slurm`); SSH access; memory others use on the slice |

## Requirements

- Python 3.12. `pip install -r requirements.txt` (laptop, mock backend, the app). Viewer: `requirements-viewer.txt`.
- GPU/HPC: also `pip install -r requirements-gpu.txt` (torch, transformers …).
- Texts: `python -m pipeline.paryaya.sources` (~60 MB, not in git). Index: `python -m pramana.index build`.

## Secrets: never in git or in chat

**AyurParam is gated**: whoever downloads it accepts BharatGen's access form with their own Hugging Face login and
uses their own read token. The secrets are the AuraDB URI and password (each person's `.env` and the Space's secrets),
the Hugging Face write token (only on the machine that runs `deploy/push_space.sh`) and the worker token (printed by
`hpc/worker.slurm` each session). Share them one-to-one, never in the group chat or the repo. `.env` is in `.gitignore`.
