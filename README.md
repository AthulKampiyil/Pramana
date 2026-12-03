# Pramāṇa

Evidence-grounded answers on **Guḍūcī as a Medhya Rasāyana**, built on **AyurParam** (BharatGen).
AyurParam writes each answer only from retrieved classical verses and knowledge-graph facts, cites a source for every
sentence, a verifier checks each sentence, and safety guardrails add cautions before the answer is shown.

Built for Techfest IIT Bombay — AyushTech Innovate 2026.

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
streamlit run app/ask.py                   # the older Streamlit version of the page (fallback)
streamlit run app/app.py                   # knowledge-graph viewer (team)
```

On Windows: `.venv\Scripts\activate` and `copy .env.example .env`.

**Model backends** (`PRAMANA_LLM` in `.env`): `mock` needs nothing and answers only from the evidence (tests,
laptops); `local` runs AyurParam with Transformers (`pip install -r requirements-gpu.txt`); `remote` calls the
GPU worker on the college HPC through an SSH tunnel. HPC steps: [`hpc/README.md`](hpc/README.md).
Without `NEO4J_PASSWORD` the facts are read straight from `data/medhya_kb.xlsx`.

## How it works

```
question → safety.check_input → synonyms.parse → retrieve.search (sheet/graph facts + verse index)
         → AyurParam (cites [E1]… per sentence) → verify.check → cautions, dose labels, disclaimer → app
```

| Module | Job |
|---|---|
| `pramana/synonyms.py` | herb by any name or script (Giloy, अमृता, amrta → Guḍūcī); memory words → Medhya vocabulary |
| `pramana/graph.py` | facts from Neo4j AuraDB, or the sheet when no database is set; cautions |
| `pramana/index.py` | BM25 verse index over SARIT, GRETIL, e-Nighantu and sheet verses; optional embeddings |
| `pramana/retrieve.py` | merge, rank and number the evidence E1…En; disagreements between texts |
| `pramana/prompts.py`, `llm.py` | grounded-answer prompt; mock / local / remote AyurParam |
| `pramana/verify.py` | every sentence must cite evidence that supports it → Verified / Unverified |
| `pramana/safety.py` | emergencies, special populations, cautions, dose requests, disclaimer |
| `pramana/pipeline.py` | `answer(question) -> Answer` |
| `pramana/cache.py` | precomputed demo answers (built on the HPC GPU) |
| `pramana/api.py` | HTTP API for the web app; also serves the built frontend |
| `web/` | the public web app (React + TypeScript, Vite): ask box, cited answer, evidence, disagreements |

## Not in git

`.env` (secrets), `private/` (VARI's compilation), `data/sources/` (downloaded texts) and built files are ignored.
Ask the team leader for `.env` values and the `private/` file; run the downloader for the texts. Details: HANDOFF §10.
Edit facts in the shared Google Sheet only; E1 commits new downloads of `data/medhya_kb.xlsx`.

## Credits and licence

Code: MIT ([`LICENSE`](LICENSE)). AyurParam: BharatGen ([model card](https://huggingface.co/bharatgenai/AyurParam)).
Validated data and the Guḍūcī verse compilation: Vaidyaratnam Ayurveda Research Institute (VARI), used with permission.
Texts: SARIT (CC BY-SA 3.0), GRETIL (CC BY-NC-SA 4.0), e-Nighantu / e-Samhita (NIIMH, CCRAS), WHO and NAMASTE
terminologies. Texts are downloaded at run time and not redistributed.
