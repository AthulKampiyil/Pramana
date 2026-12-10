# Pramāṇa

Evidence-grounded answers on **Guḍūcī as a Medhya Rasāyana**, built on **AyurParam** (BharatGen).
AyurParam writes each answer only from retrieved classical verses and knowledge-graph facts, cites a source for every
sentence, a verifier checks each sentence, and safety guardrails add cautions before the answer is shown.

Built for Techfest IIT Bombay — AyushTech Innovate 2026.

- **What changed on 10 Dec, results and the demo plan:** [`changes.md`](changes.md)
- **Status:** [`docs/STATUS.md`](docs/STATUS.md)
- **Start here:** [`HANDOFF.md`](HANDOFF.md) — context, decisions, proposal summary, data, resources.
- **Work plan:** [`PLAN.md`](PLAN.md) — what to build, in what order, by whom, until the finale.
- **Resources:** [`docs/resources.md`](docs/resources.md) — every text and terminology source, with links and licences.

## Setup

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                       # fill in the Neo4j (AuraDB) details
python -m pipeline.paryaya.sources         # download the open texts into data/sources/ (not committed)
python -m pytest                           # tests
python pipeline/build_kb.py --check        # validate the data sheet (no database needed)
python -m pramana.enighantu fetch          # optional: e-Nighantu chapters (kept local, never committed)
python -m pramana.index build              # verse index -> data/index/
python -m pramana.pipeline "Which form of Guḍūcī is used for memory?"   # one answer in the terminal
uvicorn pramana.api:app --port 8000        # web app API (+ the built frontend at http://localhost:8000)
(cd web && npm ci && npm run build)        # build the React frontend once (Node 22+); `npm run dev` for live reload
pip install -r requirements-viewer.txt && streamlit run app/app.py   # team knowledge-graph viewer (needs Neo4j)
```

On Windows: `.venv\Scripts\activate` and `copy .env.example .env`.

**Model backends** (`PRAMANA_LLM` in `.env`): `mock` needs nothing and answers only from the evidence (tests,
laptops); `local` runs AyurParam with Transformers (`pip install -r requirements-gpu.txt`; on a 6 GB laptop GPU
also set `PRAMANA_VOCAB_ON_CPU=1`); `remote` calls a GPU worker (`python -m pramana.worker`) on another machine
or on the college HPC through a tunnel. HPC steps: [`hpc/README.md`](hpc/README.md).
Without `NEO4J_PASSWORD` the facts are read straight from `data/medhya_kb.xlsx`.

## How it works

```
question → safety.check_input → synonyms.parse → retrieve.search (sheet/graph facts + verse index)
         → AyurParam, one short prompt per passage (each sentence tied to its passage [E1]…)
         → verify.check (verified / unverified, with the reason and the matching words)
         → cautions, dose labels, disclaimer → app (streamed: sources first, then each checked sentence)
```

| Module | Job |
|---|---|
| `pramana/synonyms.py` | herb by any name or script (Giloy, अमृता, amrta → Guḍūcī); memory words → Medhya vocabulary |
| `pramana/graph.py` | facts from Neo4j AuraDB, or the sheet when no database is set; cautions |
| `pramana/index.py` | BM25 verse index over SARIT, GRETIL, e-Nighantu and sheet verses; optional embeddings |
| `pramana/retrieve.py` | merge, rank and number the evidence E1…En; disagreements between texts |
| `pramana/prompts.py`, `llm.py` | grounded-answer prompt; mock / local / remote AyurParam |
| `pramana/verify.py` | every sentence must cite evidence that supports it → Verified / Unverified, with a plain reason |
| `pramana/safety.py` | emergencies, special populations, cautions, dose requests, disclaimer |
| `pramana/pipeline.py` | `answer(question) -> Answer` |
| `pramana/cache.py` | precomputed demo answers (built on a GPU) and the BAMS review sheet |
| `pramana/api.py` | HTTP API for the web app (`/api/ask`, streaming `/api/ask/stream`); also serves the built frontend |
| `web/` | the public web app (React + TypeScript, Vite): ask box, cited answer, evidence, disagreements |

## Not in git

`.env` (secrets), `private/` (VARI's compilation), `data/sources/` (downloaded texts) and built files are ignored.
Ask the team leader for `.env` values and the `private/` file; run the downloader for the texts. Details: HANDOFF §10.
Edit facts in the shared Google Sheet only; E1 commits new downloads of `data/medhya_kb.xlsx`.

## Credits and licence

Code: MIT ([`LICENSE`](LICENSE)). AyurParam: BharatGen ([model card](https://huggingface.co/bharatgenai/AyurParam)).
Validated data and the Guḍūcī verse compilation: Vaidyaratnam Ayurveda Research Institute (VARI), used with permission.
Additional Guḍūcī facts (draft, not yet reviewed): the IKS BG Samvardhan Yojana project's Medhya Rasāyana knowledge
base (IIIT Kottayam with VARI), imported with `pipeline/import_iks.py` without verse text.
Texts: SARIT (CC BY-SA 3.0), GRETIL (CC BY-NC-SA 4.0), e-Nighantu / e-Samhita (NIIMH, CCRAS), WHO and NAMASTE
terminologies. Texts are downloaded at run time and not redistributed.
