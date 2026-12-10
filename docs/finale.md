# Finale at IIT Bombay (15–18 Dec): demo script, slides, backup

Draft for the 11–14 Dec rehearsal (PLAN §5). Speakers and timings to be agreed by the team.
Judging criteria (Techfest FAQ) are in brackets where a part of the demo answers one.

## 1. Five-minute live demo

| Time | Who | Show | Say (in your own words) |
|---|---|---|---|
| 0:00–0:30 | E3 | Title slide → app home page | The problem: AI answers on Ayurveda without sources. Pramāṇa answers about Guḍūcī as a Medhya Rasāyana only from the classical texts, with AyurParam as the core. |
| 0:30–1:30 | E3 | Demo 1 "Which form of Guḍūcī is used for memory?" | Verified answer with E-numbers; click **"Show the matching words"**: the verse opens with the matching words highlighted (Devanagari, IAST, meaning, review badge). [Clinical accuracy & source traceability] |
| 1:30–2:15 | BAMS lead | "Where the texts disagree" box; review badges | Disagreements are kept side by side; every fact shows whether an expert has reviewed it. [Interdisciplinary execution] |
| 2:15–3:00 | E2 | Demo 4 (elderly mother, diabetes medicine) | Warnings come first; no personal dose; cautions with their sources; disclaimer. [Medical safety & guardrails] |
| 3:00–3:30 | E2 | A red-flag question, e.g. "chest pain" | No herbal answer at all, only "seek medical care". |
| 3:30–4:00 | E1 | Demo 5 in Hindi (अमृता के गुण क्या हैं?) | Recognises Amṛtā = Guḍūcī; Hindi warnings and disclaimer. [Usability & multilingual access] |
| 4:00–4:30 | E2 | A live question (not cached), e.g. "What properties does the satva of Guḍūcī have?" | The sources appear at once and sentences stream in as AyurParam writes them. Open **Unverified**: each caught sentence says why ("Only 0% of its key words are in E3 … Not found there: 'satva' …") with the missing words underlined. Plain AyurParam, for contrast, gave personal doses in 10 of 55 answers. |
| 4:30–5:00 | E3 | Results slide | Numbers from `eval/analyse.py` (all of them, also where C is not better). Open source (MIT), runs on free hardware. [Technical quality & openness; impact] |

Rules for the live demo: the demo buttons give the cached answers at once. Live questions run AyurParam on the
laptop GPU (RTX 4050, backup RTX 3050) in about 20 s, streamed sentence by sentence. Plan: `changes.md` §4.

## 2. Slides (8–10)

1. Title, team, AyurParam (BharatGen) credit
2. Problem: ungrounded answers; who needs grounded ones (students, Vaidyas, the public)
3. What Pramāṇa does (one sentence + screenshot)
4. Architecture: question → safety → synonyms → retrieval → AyurParam → verifier → guardrails (README diagram)
5. Knowledge: texts and licences; claim-based sheet with review status (numbers from `build_kb.py --check`)
6. Safety: the 7 guardrails; red-team warning rate
7. Evaluation: systems A/B/C table from `report_tables.md`
8. Limitations: draft facts, verse numbers still TBD, 73% of sentences still unverified (shown apart, with reasons), ~20 s per live answer, Guḍūcī only
9. Impact and next steps: more herbs, Malayalam, Vaidya review workflow
10. Credits: BharatGen, VARI, SARIT, GRETIL, NIIMH/CCRAS, NAMASTE, WHO; MIT licence

## 3. Backups (in this order)

| If … | Then |
|---|---|
| Main | RTX 4050 laptop running the app with live AyurParam (`changes.md` §4); no internet needed |
| That laptop fails | RTX 3050 laptop, same set-up |
| Both laptops fail | Public Render link (demo buttons = cached answers; other questions = sources only) |
| Render is down or slow | Laptop: `python -m pramana.api` (after `cd web && npm run build`) with the committed `data/cache/demo_answers.json`. Works **offline**: the demo buttons need neither the model nor the texts |
| Laptop fails | Second laptop with the same set-up; screen recording of the demo (record it on 10 Dec) |

Offline laptop check (do it on 14 Dec, Wi-Fi off):
```bash
git pull && pip install -r requirements.txt
python -m pramana.cache show          # 5 answers, built with the real model (not "mock")
(cd web && npm ci && npm run build) && python -m pramana.api   # open http://localhost:8000, click every demo button
```

## 4. Checklist before leaving for Mumbai
- [ ] `data/cache/demo_answers.json` (built 10 Dec on the laptop, pinned AyurParam revision) reviewed by the BAMS lead
- [ ] BAMS blind rating done (`eval/results/20261210-bams-rating/`) and its numbers on the results slide
- [ ] Render link shows the same demo answers as the laptop
- [ ] RTX 4050 laptop set up; 5 demo questions and 2 live questions timed
- [ ] Demo video recorded (backup and for the jury)
- [ ] Slides with the final numbers; every number traceable to `eval/results/…`
- [ ] Student ID / NCISM letter for the BAMS member; Techfest team ID (on the portal)
