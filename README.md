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
streamlit run app/app.py                   # knowledge-graph viewer
```

## Not in git

`.env` (secrets), `private/` (VARI's compilation), `data/sources/` (downloaded texts) and built files are ignored.
Ask the team leader for `.env` values and the `private/` file; run the downloader for the texts. Details: HANDOFF §10.
Edit facts in the shared Google Sheet only; E1 commits new downloads of `data/medhya_kb.xlsx`.

## Credits and licence

Code: MIT ([`LICENSE`](LICENSE)). AyurParam: BharatGen ([model card](https://huggingface.co/bharatgenai/AyurParam)).
Validated data and the Guḍūcī verse compilation: Vaidyaratnam Ayurveda Research Institute (VARI), used with permission.
Texts: SARIT (CC BY-SA 3.0), GRETIL (CC BY-NC-SA 4.0), e-Nighantu / e-Samhita (NIIMH, CCRAS), WHO and NAMASTE
terminologies. Texts are downloaded at run time and not redistributed.
