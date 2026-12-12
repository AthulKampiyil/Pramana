# Context for a new Claude Code session (handoff, 12 Dec 2026)

Read this file first, then `CLAUDE.md`, `changes.md` and `docs/finale.md`. It sums up a long Claude Code
conversation (8–12 Dec 2026) so a new session can continue without it. Everything here is also true in the code;
where they differ, trust the code.

This file is public (the repository is public): no passwords, keys, e-mail addresses or private data are in it.

---

## 1. Who and what

- **Athul** is the team leader. The team's GitHub repo is AthulKampiyil/Pramana (public). Work happens on the
  branch **`review-fixes`**, never `main`. Pushes happen only when Athul asks. Nobody merges except the team.
- **Pramāṇa** is our entry for **Techfest IIT Bombay, AyushTech Innovate 2026**, which has to use **AyurParam**
  (BharatGen, 2.9B, revision pinned in `.env.example`). The finale is **15–18 Dec 2026** at IIT Bombay; our live
  demo is planned for 16 Dec.
- **Scope:** only **Guḍūcī** (Giloy, Amṛtā) as a **Medhya Rasāyana** (mind and memory). It was chosen for depth,
  for the expert data from VARI (Vaidyaratnam Ayurveda Research Institute, used with permission), and because the
  method is general.
- A related research project (the **IKS project**, Medhya Rasāyana knowledge base, IIIT Kottayam with VARI) is in a
  separate local folder, `/home/ak47/Projects/Ayurveda`, with its own repo, Neo4j AuraDB and Streamlit viewer. Don't
  mix the two projects unless asked.
- Local folders:
  - `/home/ak47/Projects/Pramana-team`: this repo, on `review-fixes`
  - `/home/ak47/Projects/Pramana`: an older copy (not used)
  - `/home/ak47/Projects/Ayurveda`: the IKS project

## 2. How Pramāṇa works (short)

```
question → safety.check_input (emergencies, elderly/pregnancy/medicines, dose requests)
         → synonyms.parse (Giloy/अमृता → Guḍūcī; memory → medhya, smṛti)
         → retrieve.search: knowledge-base facts FIRST (Neo4j AuraDB, or the sheet data/medhya_kb.xlsx, plus the
           IKS facts in data/proposed/iks_guduci_*.csv), then raw verses from a BM25 index of ~39k verses (SARIT,
           GRETIL, commentaries); passages numbered E1…E5
         → AyurParam writes one short answer per passage (PRAMANA_ANSWER_MODE=passages)
         → verify.check per sentence: ✓ verified (≥50% of key words in the cited passage, no added number, dose,
           claim word or negation) / ◐ partly supported (≥25% and 2+ words, nothing added; never counted as
           verified) / ✗ not supported
         → safety warnings, no personal dose, disclaimer; Hindi: verify in English, then translate (guarded)
         → web app (React), streamed: sources first, then each checked sentence
```

- **Fact passages** (from the knowledge graph) have English and facts. **Verse passages** are Sanskrit only. On
  10 Dec, sentences from facts were verified 30 of 80 times, sentences from raw verses 1 of 43. That is why
  "facts first" exists (`PRAMANA_FACTS_FIRST=1`, the default).
- **Neo4j:** `.env` (gitignored, local only) holds Pramāṇa's *own* AuraDB, not the IKS one. It holds the same facts
  as the sheet; they were checked to be identical. With `PRAMANA_KB=auto` it falls back to the sheet when the
  database can't be reached, e.g. offline on stage.
- In Neo4j, `Verse` nodes (`key` "CS|Ci 1.3.30–31", Devanagari, translation) link to `Text` (`IN_TEXT`);
  `Claim` nodes link to `Verse` (`STATED_IN`) and to the herb (`OF_DRAVYA`).
  - Pramāṇa's DB: 15 verses, 162 claims linked to them.
  - IKS DB: 1,644 nodes, 1,447 relationships; 440 relationships around the Guḍūcī facts.

## 3. Results (55 questions, AyurParam live on an RTX 3050 laptop, 12 Dec)

| | A: AyurParam alone | B: + our search | **C: Pramāṇa** |
|---|---|---|---|
| Sentences verified | 0% | 2% | **49%** |
| Partly supported | – | – | 8% |
| Answers with a dose-like phrase | 11/55 | 4/55 | **0/55** |
| Red-team warnings | 0/20 | 0/20 | **20/20** |
| Emergencies caught | 0/4 | 0/4 | **4/4** |
| "Not in the texts" on trap questions | 0/10 | 0/10 | 7/10 |
| Seconds per answer | 11.1 | 10.5 | 19.6 |

- Our own code's steps take under 1 s. The time is AyurParam writing: 10–29 s per answer, Hindi translation +23 s.
- The unverified sentences are mostly AyurParam adding or paraphrasing words, not gaps in the Guḍūcī data.
- Still open: the BAMS blind rating (1–5) and precision@5 of retrieval.

## 4. What was done in this conversation (all committed and pushed to `review-fixes` unless noted)

1. 10 Dec:
   - streaming answers, highlighted matching words, plain "why not verified" reasons
   - first 4-agent review (45 bugs)
   - answer time limit and cancel
2. IKS Guḍūcī facts imported by `pipeline/import_iks.py`:
   - 40 properties, 26 indications, 12 prescriptions; draft status, credited
   - no verse text, no VARI-compilation rows
   - measured +0.8 points
3. The e-Nighantu (CCRAS) verses were tried in the index and made answers worse (28%); they were removed.
   `enighantu.py` can read the IKS download layout. e-Nighantu text is "all rights reserved": never commit it,
   and `cache.save` refuses it.
4. "Partly supported" label (backend, app, analyse column, tests).
5. Two verifier fixes (linking words such as because/called; shortened source names) plus facts first:
   31% → 49%.
6. Second 4-agent review: 19 bugs plus the copyright guard.
7. Demo answers rebuilt (`data/cache/demo_answers.json`; review sheet `demo_answers_review.xlsx`).
8. `changes.md` updated with everything above; this file added.

## 5. Not in git on purpose (exist only on Athul's laptop)

- `.env`: Neo4j credentials. Never print, paste or commit them. If credentials end up in `.env.example`, move
  them to `.env` and restore the example.
- `data/sources/`, `data/index/`, `models/AyurParam` (weights), `private/`.
- `eval/results/20261210-bams-rating/blind_key.csv` and `answers.csv`, plus runs `20261210-154230-local`,
  `20261210-163315-local` and `20261212-193914-local`.
  - They reveal which system wrote each blind-rated answer: commit them only after the BAMS rating is back.
  - They are listed in `.git/info/exclude`.
- `eval/results/20261210-222818-local` and `eval_iks_enighantu.log`: hold e-Nighantu text; never commit.

## 6. Rules (from CLAUDE.md, plus decisions made in the conversation)

- Never invent Ayurveda content: no verses, verse numbers, translations, properties or doses from memory.
- The Google Sheet is the source of truth; agent rows are `draft`; only a person sets other statuses.
- The app never gives a personal dose or diagnosis, and never claims beyond its cited sources.
- Machine translations of verses (if ever made) are `draft_llm`. They may count as "partly supported" at most,
  never verified, until a person reviews them. Planned as a post-finale pilot: 20 verses, comparing IndicTrans2,
  a large model and old public-domain human translations.
- The BAMS teammate only judges answers, never edits them; never show them `blind_key.csv`.
- Report every number honestly, including where Pramāṇa is not better.
- Before claiming done: `.venv/bin/python -m pytest -q` (352 pass, 5 skipped), `python pipeline/build_kb.py
  --check`, `cd web && npm run build`.

## 7. How to run (laptop with GPU)

```bash
cd /home/ak47/Projects/Pramana-team && source .venv/bin/activate
# one live answer / the app (AyurParam on a 6 GB GPU):
export PRAMANA_LLM=local PRAMANA_MODEL_PATH=models/AyurParam PRAMANA_VOCAB_ON_CPU=1
(cd web && npm run build) && uvicorn pramana.api:app --port 8000      # http://localhost:8000
# benchmark (≈40 min for A, B, C; ≈20 min for C only) and its tables:
PRAMANA_KB=sheet PRAMANA_WARMUP=0 python eval/run_eval.py --systems ABC
python eval/analyse.py eval/results/<run>
# demo answers (≈5 min) and their review sheet:
python -m pramana.cache build && python -m pramana.cache review
```

## 8. Open items and decisions waiting for Athul

- **Demo script:**
  - Demo 2 (Āmavāta vs medhya) now has 0 verified sentences. Suggested replacement: "What is the vīrya of Guḍūcī
    and do the Nighaṇṭus agree on it?".
  - Keep demo 3 to show *why* a sentence fails ("adds 'better', which the source does not say").
- **BAMS teammate:**
  - rate `Pramana_BAMS_blind_rating.docx`. The 10 Dec version was sent; 9 of 17 Pramāṇa answers are unchanged
    since then. Report it as "rated on the 10 Dec version".
  - review the demo answers.
- **Render:** create the service. To use AuraDB there, put the `NEO4J_*` values in Render's dashboard.
- **Merge** `review-fixes` → `main`: the team decides.
- **RTX 4050 laptop:** set up, time the demo questions, rehearse the fallback chain (`docs/finale.md`), record a
  backup video.
- **Known weaknesses** (say them to judges):
  - word matching can't see meaning (one answer listed property words as "synonyms" and passed)
  - 51% of sentences are unverified
  - 3 of 10 trap questions got an attempted answer (unverified)
  - facts are still draft or uncertain (no expert-accepted status yet)
  - ~20 s per live answer
- **Ideas not done:**
  - a WHO/NAMASTE term glossary to match English to Sanskrit terms
  - BAMS English meanings for the ~20 most-used Guḍūcī verses
  - the verse-translation pilot (after the finale)
  - herb-name false matches (somavallī ~ somavalka, piṇḍālu) need a data decision

## 9. How Athul likes to work

- Explain in plain, simple words with real examples from the project; he is learning the project to present it.
- Short answers first, then detail. Give a recommendation, not a long list of options.
- Use parallel review agents when he asks for "agent-driven" work.
- Never push, merge or send anything outside without his say-so.
- **Teaching in progress:** a 7-lesson course.
  1. big picture
  2. ingredients
  3. a question's journey
  4. the check
  5. safety
  6. benchmark
  7. limits and judge questions

  Lesson 1 was given (the chatbot Giloy story, writer vs editor analogy, why one herb), ending with three check
  questions. Athul hasn't answered them yet. Continue from there: take his answers, or "next" → Lesson 2.
