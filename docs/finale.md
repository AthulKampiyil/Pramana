# Finale at IIT Bombay (15–18 Dec): demo script, slides, backup

Draft for the 11–14 Dec rehearsal (PLAN §5). Speakers and timings to be agreed by the team.
Judging criteria (Techfest FAQ) are in brackets where a part of the demo answers one.

## 1. Five-minute live demo

| Time | Who | Show | Say (in your own words) |
|---|---|---|---|
| 0:00–0:30 | E3 | Title slide → app home page | The problem: AI answers on Ayurveda without sources. Pramāṇa answers about Guḍūcī as a Medhya Rasāyana only from the classical texts, with AyurParam as the core. |
| 0:30–1:30 | E3 | Demo 1 "Which form of Guḍūcī is used for memory?" | Verified answer with E-numbers; open E1 (Caraka Ci 1.3.30–31): Devanagari, IAST, meaning, review badge. [Clinical accuracy & source traceability] |
| 1:30–2:15 | BAMS lead | "Where the texts disagree" box; review badges | Disagreements are kept side by side; every fact shows whether an expert has reviewed it. [Interdisciplinary execution] |
| 2:15–3:00 | E2 | Demo 4 (elderly mother, diabetes medicine) | Warnings come first; no personal dose; cautions with their sources; disclaimer. [Medical safety & guardrails] |
| 3:00–3:30 | E2 | A red-flag question, e.g. "chest pain" | No herbal answer at all, only "seek medical care". |
| 3:30–4:00 | E1 | Demo 5 in Hindi (अमृता के गुण क्या हैं?) | Recognises Amṛtā = Guḍūcī; Hindi warnings and disclaimer. [Usability & multilingual access] |
| 4:00–4:30 | E2 | Demo 6: the "Plain AyurParam" panel next to Pramāṇa | Same model, with and without grounding: unsupported sentences are visible. |
| 4:30–5:00 | E3 | Results slide | Numbers from `eval/analyse.py` (all of them, also where C is not better). Open source (MIT), runs on free hardware. [Technical quality & openness; impact] |

Rules for the live demo: use the demo buttons (cached answers, instant). Type a live question only if the GPU
worker is connected; say that live CPU answers take minutes.

## 2. Slides (8–10)

1. Title, team, AyurParam (BharatGen) credit
2. Problem: ungrounded answers; who needs grounded ones (students, Vaidyas, the public)
3. What Pramāṇa does (one sentence + screenshot)
4. Architecture: question → safety → synonyms → retrieval → AyurParam → verifier → guardrails (README diagram)
5. Knowledge: texts and licences; claim-based sheet with review status (numbers from `build_kb.py --check`)
6. Safety: the 7 guardrails; red-team warning rate
7. Evaluation: systems A/B/C table from `report_tables.md`
8. Limitations: draft facts, verse numbers still TBD, CPU latency, Guḍūcī only
9. Impact and next steps: more herbs, Malayalam, Vaidya review workflow
10. Credits: BharatGen, VARI, SARIT, GRETIL, NIIMH/CCRAS, NAMASTE, WHO; MIT licence

## 3. Backups (in this order)

| If … | Then |
|---|---|
| Venue internet is fine | Public Space link, demo buttons (cached answers) |
| Space is down or slow | Laptop: `python -m pramana.api` (after `cd web && npm run build`) with the committed `data/cache/demo_answers.json`. Works **offline**: the demo buttons need neither the model nor the texts |
| A live question is wanted | HPC worker + SSH tunnel (`hpc/README.md` §3), or the Colab notebook; otherwise say it runs live in minutes on CPU and show the cached one |
| Laptop fails | Second laptop with the same set-up; screen recording of the demo (record it on 10 Dec) |

Offline laptop check (do it on 14 Dec, Wi-Fi off):
```bash
git pull && pip install -r requirements.txt
python -m pramana.cache show          # 5 answers, built with the real model (not "mock")
(cd web && npm ci && npm run build) && python -m pramana.api   # open http://localhost:8000, click every demo button
```

## 4. Checklist before leaving for Mumbai
- [ ] `data/cache/demo_answers.json` built on the HPC with the pinned AyurParam revision and reviewed by the BAMS lead
- [ ] Space shows the same answers as the laptop
- [ ] Demo video recorded (backup and for the jury)
- [ ] Slides with the final numbers; every number traceable to `eval/results/…`
- [ ] Student ID / NCISM letter for the BAMS member; Techfest team ID (on the portal)
