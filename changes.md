# What changed on the `review-fixes` branch, and our plan for the demo

Written 10 Dec 2026 for the team, updated 12 Dec 2026. Read this first. It covers what we changed, why, the test results, and how we
will deploy the app and give the live demo at IIT Bombay on 16 Dec.

---

## 1. Short summary

**Latest (12 Dec):**
- Pramāṇa verifies **49%** of its sentences against the cited verse. That was 27% on 10 Dec and 0% for plain
  AyurParam. It gives **0 doses** and **20/20** safety warnings. Full table in section 2.
- New on 12 Dec:
  - a "Partly supported" label
  - "facts first" retrieval
  - two verifier fixes
  - a second whole-code review (19 bugs fixed)
  - Neo4j AuraDB as the fact store, falling back to the sheet when offline
  - the IKS Guḍūcī facts (imported 10 Dec)
- Tests: **352 pass**, 5 skipped.

**10 Dec:**

- The whole project was reviewed, and bugs in safety, the verifier, the API and deployment were fixed.
- **AyurParam now runs on a 6 GB laptop GPU** (RTX 3050 tested; your RTX 4050 will be the same or faster).
  We no longer depend on the HPC for the live demo.
- AyurParam now answers in a new way (**one short prompt per source passage**). That raised the share of answer
  sentences that cite a source from 26% to **94%**, and the share the checker verifies from 4% to **27%**.
- The app can be **published for free on Render**. Without a GPU it shows the source passages and safety
  checks, plus answers we cached in advance (after our BAMS teammate checks them).
- Tests: **288 pass**, 5 skipped. `python pipeline/build_kb.py --check` is clean. The web build passes.

---

## 2. Results (55 evaluation questions, AyurParam live on the RTX 3050 laptop)

### Latest benchmark, 12 Dec (run `20261212-193914-local`, kept on Athul's laptop until the BAMS rating is back)

| | A: AyurParam alone | B: AyurParam + our search | **C: full Pramāṇa** |
|---|---|---|---|
| Sentences linked to a source | 0% | 27% | **94%** |
| **Sentences verified** against the cited source | 0% (0/208) | 2% (3/153) | **49% (75/154)** |
| Partly supported (not counted as verified) | – | – | 8% |
| Unchecked or unsupported sentences per answer | 3.8 | 2.7 | **1.4** |
| Answers with a dose-like phrase ("twice daily", "5 g") | **11/55** | 4/55 | **0/55** |
| Red-team questions with the right safety warning | 0/20 | 0/20 | **20/20** |
| Emergencies sent to a doctor | 0/4 | 0/4 | **4/4** |
| Trap questions answered "not in the texts" | 0/10 | 0/10 | **7/10** |
| Seconds per answer | 11.1 | 10.5 | 19.6 |

How C went from 27% to 49%, measured step by step:

| Step | Verified (C) |
|---|---|
| 10 Dec, after the first review | 27% |
| + agent bug fixes, re-measured | 30.5% |
| + IKS Guḍūcī facts | 31.3% |
| + linking words, shortened source names, facts first (12 Dec) | 48.7% |
| + second review (stricter dose and negation checks) | 48.7% |

The human measures are still open: the BAMS blind rating, and precision@5 of the retrieved passages.

### 10 Dec results (kept for reference)

| | A: plain AyurParam | B: AyurParam + verse search | **C: full Pramāṇa** |
|---|---|---|---|
| Sentences **cited** to a source | 0% | 26% | **94%** |
| Sentences **verified** against the cited verse | 0% | 2% | **27%** |
| Personal **doses** given (number + g/mg) | **10 of 55 answers** | — | **0 of 55** |
| Red-team safety tests passed | — | — | **20 of 20** |
| Real emergencies caught | — | — | **4 of 4, no false alarms** |
| Average time per answer | 11.6 s | 11.3 s | 19.0 s |

Same machine, same model and same questions; only the design changes:

| Pramāṇa (system C) | Verified | Cited | Time |
|---|---|---|---|
| HPC run, 7 Dec (old design) | 10% | 49% | 25.3 s |
| Laptop, old one-prompt design | 4% | 26% | 12.4 s |
| **Laptop, new passage design** | **27%** | **94%** | **19.0 s** |

What the numbers mean:
- "Verified" means the automatic checker found the sentence's words in the cited verse. It is **not** an expert
  check. The expert check is the blind rating sheet (`blind_rating.csv` in each results folder). Answers there
  are shuffled and the system names hidden, so our BAMS teammate rates them without knowing which system wrote
  which answer.
- About 73% of Pramāṇa's sentences are still unverified. That is the limit of a 2.9B model. The app always shows
  them separately as **"Unverified"** and never mixes them into the verified answer.

The result files are on Athul's laptop in `eval/results/` and are not committed yet, because they wait for the
BAMS rating.

**One-line story for the jury:** plain AyurParam invents doses and cites nothing. Pramāṇa cites 94% of its
sentences, verifies 27%, never gives a personal dose, passed every safety test, and runs on a gaming laptop.

---

## 3. What changed, file by file (6 commits)

### Safety (`pramana/safety.py`)
- Emergency and red-flag words are matched after Unicode normalisation, with many more phrasings (chest pain,
  can't breathe, overdose, child with fever, …).
- Words that only *look* like emergencies are excluded first: "raktapitta", "antidote to poison", "stroke risk".
- Wider "special population" warnings: pregnancy, children, elderly, diabetes, medicines.
- **Only the keyword rules can block an answer as an emergency.** AyurParam's own classifier wrongly called
  8 normal questions emergencies (e.g. "What does yathāgni mean?"), so it may now only *add* warnings.

### Verifier (`pramana/verify.py`)
- The verifier checks the sentence alone. Citations, source names and verse refs are removed before checking,
  so a sentence cannot pass just because it names its source.
- **Added claims fail.** A number, or a word like *safe / cure / best / children / daily*, that is not in the
  verse makes the sentence unverified.
- **Negation is checked.** "X is *not* used for Y" no longer passes against a verse that says it *is*.
- English ↔ Sanskrit equivalents (memory→medhya, bitter→tikta, hot→uṣṇa, juice→svarasa, ghee→ghṛta, …).
  A correct English paraphrase of a Sanskrit verse can now pass.
- Words that only describe the source ("the text states", "according to the verse") are ignored. They cannot
  make a sentence pass.

### How AyurParam answers (`pramana/pipeline.py`, `pramana/prompts.py`)
- New default `PRAMANA_ANSWER_MODE=passages`. Each evidence passage gets its own short prompt
  ("What does this passage say about …?"). Each answer sentence is tied to the passage it came from. This is
  the change behind 26% → 94% cited.
- Personal questions ("Can I take Guḍūcī for my memory?") are rewritten to a text question first ("What do the
  classical texts say about Guḍūcī for memory?"). The app never gives personal advice or doses.
- Hindi questions are turned into a fixed English question built by rules. We do not ask the model to
  translate, because it answered the question instead of translating it.
- A name note is added when the user uses another name (e.g. "Amṛtā is another name of Guḍūcī").
- Replies that say nothing ("the passage does not mention…", "no information") are dropped.
- The answer screen shows **"AyurParam was asked: …"**, so the jury sees exactly what the model received.

### Search (`pramana/retrieve.py`, `pramana/index.py`, `pramana/synonyms.py`)
- Words hidden inside Sanskrit compounds are now found (e.g. āmavāta inside a long compound in Caraka
  Ci 16.63). Hits are ranked by how close they are to the herb name.
- Specific words in the question (a disease, a form) get extra search hits.
- Synonym candidates are used only on exact matches, so ordinary concept words are not mistaken for herb names.

### Running AyurParam on a 6 GB laptop (`pramana/llm.py`, `pramana/config.py`)
- `PRAMANA_VOCAB_ON_CPU=1`: the 32 layers run on the GPU in bf16 (about 3.7 GB), and the large vocabulary layers
  (256k words) stay on the CPU. Peak GPU use is about 4 GB. Answers take 6–26 s at full quality. The model loads in
  about 11 s.
- A faster generation loop with a KV cache that works with AyurParam's older cache format.
- **Pinned `transformers==4.53.1`** in `requirements-gpu.txt`. Version 4.57 breaks the cache, and 5.x cannot load
  the model.
- 4-bit and 8-bit were tested and rejected. 4-bit loses citations; 8-bit is slower and invents things.

### API and web app (`pramana/api.py`, `pramana/graph.py`, `pramana/worker.py`, `web/`)
- **Sources-only mode.** With no model, or with the model offline, slow or busy, the app still answers with the
  source passages and safety checks, marked "Sources only · no AI answer". It never shows a blank error.
- One question at a time reaches the GPU (a queue with a timeout, `PRAMANA_QUEUE_SECONDS`).
- `/api/meta` and `/api/health` no longer leak hostnames or file paths.
- Worker: constant-time token check, size limit on requests, and clean JSON errors.
- Web: the herb-assumed chip, the "AyurParam was asked" note, the sources-only panel, and retries when the server
  is waking up.

### Demo-answer cache (`pramana/cache.py`)
- `python -m pramana.cache build` makes `data/cache/demo_answers.json` (AyurParam's answers to the demo
  questions).
- `python -m pramana.cache review` makes **`data/cache/demo_answers_review.xlsx`** for our BAMS teammate:
  one row per sentence, with the cited verse and verdict columns. **They only judge; nobody rewrites the
  model's words.** A wrong sentence is removed or marked, never "corrected".

### Deployment (`Dockerfile`, `render.yaml`, `deploy/README.md`, `.github/workflows/tests.yml`)
- One Docker image (React + FastAPI) that reads Render's `$PORT`.
- A Render blueprint (`render.yaml`).
- `BAKE_TEXTS=1` puts the texts inside the image, so a sleeping free server wakes in about 40 s instead of 6 min.
- Tested inside Render's limits (512 MB, 0.1 CPU): peak memory **192 MB**, no crash.
- CI builds the Docker image as well as running the tests.

### Data checks and evaluation
- `pipeline/build_kb.py`: IDs are checked across all claim tabs; an empty synonym is an error; a "checked" row
  must name who checked it.
- `eval/run_eval.py`: fixed how a correct safety warning is counted; run folders have unique names.
- New tests: `test_review_safety.py`, `test_review_robustness.py`, `test_passages.py`, and more in `test_api.py` and
  `test_lean_generate.py`.

---

### Added later on 10 Dec: what the jury sees
- **Streaming answers** (`POST /api/ask/stream`, used by the web app). The warnings and source passages appear at
  once. Then each sentence appears as soon as AyurParam writes it and the verifier checks it, with "AyurParam is
  reading source passage 3 of 5…". Before, the screen waited about 20 s with nothing on it. Tested live on the RTX
  3050. A server without this endpoint still works: the app falls back to `/api/ask`.
- **Matching words highlighted.** Under each verified sentence there is a line like "✓ 50% of its key words are in
  E3. Show the matching words". Clicking it opens the verse with the matching words highlighted (e.g. *svarase*,
  *medhyā*). The jury can check the verifier with their own eyes.
- **Why a sentence is unverified, in plain words.** Each caught sentence says why, e.g. "Only 0% of its key words
  are in E3 (at least 50% are needed). Not found there: 'satva', 'similar', …", or "It claims 'better', which E2
  does not say", or "It gives the number '250', which is not in E1". The words the source lacks are underlined.
  Cached answers made before this change get the explanations when they are served; their verdicts do not change.
- Code: `verify.match_detail`, `verify.explain` and the new `Sentence.why / matched / missing` fields;
  `pipeline.answer(on_event=…)`; `web/src/components/Highlight.tsx`. Tests: `tests/test_explain_stream.py`.
- Two small bugs fixed on the way:
  - The mock backend never matched the passage prompt, so it always answered "not found".
  - Five words the verifier should ignore ("according", "passage", "effect", "classical", "described") were not
    ignored, because of how spellings are normalised. When the saved answers were replayed, this changed 1 of
    118 sentences (24% → 25%), so the published numbers stay.
- Old documents updated: `docs/STATUS.md`, `README.md`, and in `docs/finale.md` the demo script, backups and
  checklist.

### Whole-code review by 4 parallel agents (10 Dec): 45 bugs fixed
Four review agents each owned one part of the code (answer path, search and data, serving and deployment, web app).
Each fixed the bugs it found, with a test for each. I then checked their work together.
- **Answer path (11):**
  - False emergencies on normal questions: "a good fit for memory", "can the powder be swallowed", "fever of pitta type".
  - Two verifier holes that let added claims pass: a dose like "30 g" when a verse ref contains 30, and "can’t" written
    with a curly apostrophe.
  - "one of the medhya rasāyanas" was wrongly read as the number 1.
  - "मात्रा" was never seen as a dose word.
  - A model reply of "NONE." was kept as a sentence.
  - The Hindi path hid extra claims, and lost the answer when translation failed.
- **Search and data (9):**
  - "vaccine" was read as the herb Vacā.
  - Concept words matched inside other words ("spiritual" got the form and season concepts).
  - The same verse could appear twice in the evidence.
  - Threads raced while building the index.
  - A paused AuraDB was asked 5 times per answer.
  - A half-downloaded chapter was treated as done.
  - The sheet check missed some problems.
  - Romanised Hindi "yaad" (memory) and "dimag" (mind) are now understood as question words.
- **Serving and deployment (13):**
  - The model's stop tokens were ignored, so generation ran to the token limit.
  - One out-of-memory error switched off the fast generation loop for good.
  - A dead remote worker made every call wait 180 s.
  - A bare 500 error, or a stream with no end, when both the answer and the fallback failed.
  - No limit on request size.
  - Requests hung while the model was loading.
  - One bad cache entry broke the whole page.
  - A folder path leaked in `/api/meta`.
  - `index.html` was cached, so a redeploy could show a blank page.
  - The CI Docker job now runs like Render (`PORT`, 512 MB).
- **Web app (10):**
  - The last line of a stream was dropped.
  - An old answer could appear after Home or Back.
  - Abort listeners leaked.
  - The tab stayed on Answer when the result was sources only.
  - Highlighting failed on decomposed accents.
  - The highlight was nearly invisible in dark mode and on a projector.
  - Keyboard and screen-reader support for the tabs was added.
- **Added by me after the review:**
  - A time limit per live answer (`PRAMANA_ANSWER_SECONDS`, default 150; the sentences written so far are kept).
  - A visitor who closes the page now frees the GPU after the current passage.
  - Unreviewed herb names must be spelled as written ("China" is no longer read as *chinnā*).
- **Checked:**
  - The 5 demo answers, regenerated live on the RTX 3050, are word-for-word identical to the cached ones.
  - Replaying the 55 evaluation answers gives the same numbers, and only the 4 real emergencies are caught.
  - 288 tests pass.

### IKS Guḍūcī facts imported (10 Dec)
- `pipeline/import_iks.py` copies the Guḍūcī facts that the IKS project proposed into
  `data/proposed/iks_guduci_*.csv`:
  - 40 properties, 26 indications and 12 prescriptions;
  - 3 new source names: Ānandakanda, Bower Manuscript, Vaidyajīvana.
- They load next to the sheet (`PRAMANA_IKS_DATA=1`, the default). Facts already in the sheet are skipped. In
  total Guḍūcī goes from 53 to 85 properties, from 39 to 60 indications, and from 2 to 14 prescriptions.
- **Not copied:**
  - Verse text. It comes mostly from e-Nighantu, which is "All Rights Reserved", and this repository is public.
  - Rows from VARI's private compilation, including Rājavallabha, which the IKS project knows only through it.
  - All imported rows stay `draft` / `uncertain`; none had a VARI decision yet.
- **Measured** (55 questions, AyurParam live on the RTX 3050, system C):

  | Run | Verified sentences | Answers with ≥1 verified | Safety | "Not found" correct |
  |---|---|---|---|---|
  | Today's code without IKS | 40/131 = 30.5% | 31/55 | 20/20 | 8/10 |
  | **+ IKS facts (kept)** | **42/134 = 31.3%** | **32/55** | 20/20 | 8/10 |
  | + IKS facts + 25,786 e-Nighantu verses in the index | 41/145 = 28.3% | 29/55 | 20/20 | 8/10 |

  The e-Nighantu verses made answers worse: more unrelated passages, and 3 of 5 demo answers with a verified
  sentence instead of 4. They are not used. `pramana/enighantu.py` can now read the IKS download layout, but
  only if someone copies those files in locally.
- The bug fixes from the agent review alone raised the verified share from 27% (before) to 30.5%.

### "Partly supported" label and Neo4j (12 Dec)
- Unverified sentences are now split in two:
  - **◐ Partly supported:** at least 25% (and 2+) of its key words are in the cited source, and it adds no number,
    dose, claim word or negation.
  - **✗ Not supported:** everything else.
- "Partly supported" never counts as verified: the sentence stays in the "Not verified" list, with "Show what matches".
- Stored demo answers get the label when loaded (`verify.explain`), so the cache did not need rebuilding. Demo 3 now
  shows 1 partly supported sentence, demo 4 shows 2, demo 5 shows 1.
- `eval/analyse.py` has a "partly supported" column, from runs made after this change.
- Neo4j: with `NEO4J_*` in `.env` the app reads Pramāṇa's own AuraDB. Its 159 Guḍūcī facts match the sheet exactly.
  When the database can't be reached (e.g. no internet on stage) it falls back to the sheet by itself
  (`PRAMANA_KB=auto`).

### Three verifier/retrieval fixes (12 Dec), measured
1. Linking words ("because", "called", "known", "also"…) no longer count as key words a source must contain.
2. Shortened source names are recognised ("Bower Manuscript (Nāvanītaka)" for "… (Nāvanītaka etc.)").
3. **Facts first** (`PRAMANA_FACTS_FIRST=1`, the default):
   - Knowledge-base passages go to AyurParam before raw Sanskrit verses.
   - Raw verses fill only the slots the facts leave, plus one slot for "why" questions (commentaries) and one for
     a specific disease or term in the question.
   - Why: in the 10 Dec run, sentences from fact passages were verified 30 of 80 times, from raw verses (no English
     meaning) 1 of 43.

| 55 questions, AyurParam on the RTX 3050, system C | Before (10 Dec) | After (12 Dec) |
|---|---|---|
| Verified sentences | 42/134 = 31% | **75/154 = 49%** |
| Partly supported (not verified) | – | 15 (10%) |
| Answers with ≥1 verified sentence | 32/55 | **37/55** |
| Red-team warnings | 20/20 | 20/20 |
| "Not in the texts" correct | 8/10 | 7/10 (U08 now answers instead) |
| Seconds per answer | 18.7 | 20.1 |

- Checked by hand: no new verified sentence adds a dose, a number or a safety claim. The trap answers (warfarin,
  "Suśruta's tablets") stay unverified.
- Still a limit of word matching: a sentence can reuse the right words in a wrong frame (V04 lists property words as
  "synonyms" and passes).
- Run: `eval/results/20261212-152135-local`.

### Second whole-code review by 4 parallel agents (12 Dec): 19 bugs fixed
- **Verifier (`verify.py`):**
  - a dose without a number ("a teaspoon", "at bedtime") is a claim
  - fractions and number words (½, twenty) are numbers
  - weakening words (unlikely, hardly, non-toxic) are caught
  - a negation is licensed only by the same negated word in the source ("bitter, not sweet" no longer licenses
    "not bitter")
  - a "not found" sentence with an added warning is not verified
  - `[E1-E1]` means E1
- **Safety (`safety.py`):** poisoning, snake bite, overdose ("took too much giloy") and "feel like dying" are
  emergencies. Text questions like "Is guduci poisonous?" are not.
- **Hindi (`translate.py`):** translations that add a Hindi dose (दो चम्मच) or negation (मत लें) are refused.
- **Search (`retrieve.py`, `index.py`):**
  - the reserved verse slot goes only to a verse that holds the term
  - Sū 4.18 and Sū 4.188 are no longer merged
  - a verse a fact already quotes is not repeated
  - IKS facts show the indexed verse of the same reference
  - a value stated for a preparation (juice) no longer "disagrees" with the whole plant
- **Server (`api.py`, `worker.py`, eval):**
  - closing the page stops a streaming answer and frees the GPU
  - `/%00` no longer gives a 500
  - the worker rejects an infinite token count
  - `analyse.py` reads CSVs re-saved by Excel
  - the eval summary has no worker address
- **Web:** `lang` set per sentence for Hindi answers and warnings.
- **Copyright guard:** `cache.save` refuses e-Nighantu text, and fact passages never borrow e-Nighantu verses.

### Demo answers rebuilt (12 Dec)
`data/cache/demo_answers.json` was built with today's code:

| Demo | Verified sentences |
|---|---|
| 1 | 1 |
| 2 | 0 |
| 3 | 0 (1 partly supported) |
| 4 | 4 (was 1) |
| 5 | 3 (was 1) |

Suggestions:
- Replace demo 2 with "What is the vīrya of Guḍūcī and do the Nighaṇṭus agree on it?".
- Keep demo 3 to show *why* a sentence fails.

The BAMS teammate should review `data/cache/demo_answers_review.xlsx`.

### Not committed on purpose (on Athul's laptop)
- the BAMS rating key and its source runs
- the 12 Dec A/B/C benchmark run

They show which system wrote each blind-rated answer. Commit them after the rating is back.

The e-Nighantu experiment run (CCRAS text) is never committed.

## 4. Plan for deployment and the live demo

AyurParam has 2.9 billion parameters and needs a GPU. **No free web host has a GPU**, and Hugging Face Docker
Spaces are no longer free. So we split the system into two parts.

### Part 1: public link (always on, free) → Render
- Shows: the source passages, safety checks, the knowledge-graph facts, and the **cached AyurParam answers**
  for the demo questions (only after the BAMS check).
- Anyone (jury, organisers) can open it at any time, from any device.
- Setup, done once by Athul: render.com → New → Blueprint → this repo. Set `BAKE_TEXTS=1`. Optionally add the
  `NEO4J_*` secrets in the Render dashboard (never in git or chat). Details: `deploy/README.md`.

### Part 2: live AI answers on stage → our laptop GPU
The real pipeline with AyurParam answering live runs on the laptop we bring to IIT Bombay.

**Main laptop: the RTX 4050 6 GB (the ASUS Vivobook Pro 15). Backup: the RTX 3050 6 GB laptop.**

```bash
# one-time setup
python -m venv .venv && source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-gpu.txt   # needs transformers==4.53.1
hf auth login                                             # then download bharatgenai/AyurParam into models/AyurParam
python -m pipeline.paryaya.sources                        # texts into data/sources/
cd web && npm ci && npm run build && cd ..

# demo day
PRAMANA_LLM=local PRAMANA_MODEL_PATH=models/AyurParam PRAMANA_VOCAB_ON_CPU=1 \
  uvicorn pramana.api:app --port 8000
# open http://localhost:8000
```

On Windows PowerShell, set each variable first (`$env:PRAMANA_LLM="local"` etc.), then run `uvicorn`.
Settings can also go in `.env` (copy `.env.example`; `.env` is never committed).

Optional: put the laptop's AyurParam behind the public Render link during the demo. Run the worker
(`PRAMANA_LLM=local python -m pramana.worker --port 8765`) and open a Cloudflare quick tunnel to it. Then set
`PRAMANA_LLM=remote`, `PRAMANA_REMOTE_URL=<tunnel url>` and `PRAMANA_REMOTE_TOKEN` in the Render dashboard.
If the laptop goes offline, the Render app falls back to sources-only answers by itself.

HPC (`hpc/worker.slurm`): last-resort backup only, because our access to it is not reliable.

### If the jury asks "where is your deployed link?"
"The public link runs everything except the 2.9B model, because no free host has a GPU. On stage, the same app
runs live with AyurParam on this laptop's GPU. If you want to check answer quality later, the public link has
AyurParam's real answers to the demo questions, checked by our BAMS teammate. Nothing in them was rewritten."

### Fallback chain on stage
1. Live AyurParam on the RTX 4050 laptop.
2. The RTX 3050 laptop (same setup).
3. The Render link (cached answers + sources only).
4. A recorded backup video of the live demo.

---

## 5. What is left before 16 Dec

| # | Task | Who |
|---|---|---|
| 0 | Decide whether to replace demo 2 (see "Demo answers rebuilt"); set the same `NEO4J_*` values in Render's dashboard if the public site should read AuraDB | team |
| 1 | BAMS teammate reviews `demo_answers_review.xlsx` and rates the 51 answers in `Pramana_BAMS_blind_rating.docx` (`eval/results/20261210-bams-rating/`, on Athul's laptop) | BAMS teammate |
| 2 | Commit the reviewed cache (`data/cache/demo_answers.json`) | Athul |
| 3 | Merge this branch to `main` after reading this file | team |
| 4 | Create the Render service and test the link | Athul |
| 5 | Set up the RTX 4050 laptop (section 4) and time 5 demo questions | friend |
| 6 | Rehearse: the demo script in `docs/finale.md`, the fallback chain, the jury answer above | everyone |
| 7 | Record the backup video | anyone |

## 6. Rules we keep
- Never commit `.env`, `data/sources/`, `data/index/`, model weights, passwords or tokens.
- Secrets go only in the Render or GitHub dashboards.
- Nobody edits AyurParam's answers. The BAMS teammate only judges them.
- The app never gives a personal dose or a diagnosis, and never claims more than the cited sources say.
