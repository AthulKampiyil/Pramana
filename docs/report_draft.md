# Pramāṇa: Evidence-Grounded Answers on Guḍūcī as a Medhya Rasāyana, Built on AyurParam

**Technical-clinical report, Phase 2. DRAFT** (28 Nov 2026), written from the repository. To be checked and
completed by the team (owner E3, clinical sections BAMS lead). Text in `[[…]]` is to be filled; every number in
`[[…]]` comes from the file named next to it (docs/report_outline.md).

Team: [[names, roles]] · Repository: https://github.com/AthulKampiyil/Pramana (MIT) · App: [[Space link]]

---

## 1. Problem and scope

Large language models answer Ayurveda questions fluently but without showing where an answer comes from, and they
cannot tell a classical statement from a modern assumption. For a student, a Vaidya or a member of the public, an
answer is only useful if each statement can be traced to a verse and if risky situations are recognised first.

Pramāṇa ("valid means of knowledge") answers questions about **one herb in depth, Guḍūcī (*Tinospora cordifolia*,
Giloy), as a Medhya Rasāyana**, using only classical texts. It shows which form (*kalpanā*) and vehicle (*anupāna*)
the texts give for which purpose, the reasoning the commentators offer, and where the texts disagree. Other
indications are included only to compare forms and vehicles across purposes (decision D1, after advice from VARI).

## 2. System architecture

```
question (English / Hindi; Sanskrit in IAST or Devanagari)
 → safety check (emergency red flags; pregnancy, children, older adults, chronic illness, medicines, dose requests)
 → understanding (the herb under any of its names; everyday words → Medhya vocabulary)
 → retrieval (knowledge-graph facts grouped per verse + verse index) → numbered evidence E1…En
 → AyurParam writes the answer from E1…En only, citing an E-number after every sentence
 → verifier: each sentence must cite existing evidence that supports it → Verified / Unverified
 → cautions from the knowledge graph, dose labels, disclaimer → answer screen
```

**AyurParam is the only model that writes text** (BharatGen, 2.9B parameters, used as released). It has four roles:
writing the grounded answer, checking each sentence against its evidence (YES/NO, on GPU), classifying safety
categories the keyword rules miss (on GPU), and the plain baseline for comparison. A small multilingual embedding
model can be switched on for ranking only; it never writes or judges text.

**Understanding the question.** A herb is recognised by any of its names in any script: the data sheet's names and
synonyms, the 31 names that the Paryāya Finder extracted from Rājanighaṇṭu 3.13–16 and Amarakośa 2.4, everyday
names (Giloy) and declined forms (*guḍūcyāḥ*). Devanagari is transliterated to IAST. Everyday words (memory,
forgetful, याददाश्त) are mapped to the Medhya search vocabulary (medhya, rasāyana, āyuṣya, vayaḥsthāpana …).

**Retrieval.** Two sources are merged. (a) The knowledge graph: every fact is a claim linked to the herb, the
value and the verse, with a review status (draft → self-checked → accepted / edited / rejected); facts of one
verse are grouped into one evidence item with its Devanagari text and English meaning. (b) A BM25 index over
[[39,474]] passages (`python -m pramana.index build`): the complete Caraka, Suśruta and Aṣṭāṅga Hṛdaya (SARIT),
Cakrapāṇi's Āyurvedadīpikā on Caraka (6,049 passages), Rājanighaṇṭu, Aṣṭāṅganighaṇṭu, part of Bhāvaprakāśa and
Amarakośa (GRETIL), and e-Nighantu chapters. Herb names are matched inside compounds; names that are also common
words (e.g. *śyāmā*, *rasāyanī*) are ignored for matching, and long Sanskrit stems also match their declined forms.
Facts that are verse-cited and reviewed rank first; some slots are always kept for verses from the texts, and
"why" questions add commentary passages on preparation and properties.

**Verification.** Every sentence must cite at least one E-number that exists, and its content words must be found
in the cited evidence (on GPU, AyurParam must also answer YES). Sentences that fail are not deleted but moved to a
labelled **Unverified** section (decision D3), so the reader sees exactly what is and is not supported.

**Deployment.** The public app runs on a free Hugging Face Space (CPU). The demo answers are generated once on a
GPU (college HPC; Colab as backup) and cached, so they appear instantly; other questions run live. The same code
runs on a laptop with a `mock` backend for development and tests (53 automated tests, run on every push).

## 3. Knowledge sources

| Source | Content | Licence / use |
|---|---|---|
| SARIT TEI | Caraka, Suśruta, Aṣṭāṅga Hṛdaya (complete); Cakrapāṇi's Āyurvedadīpikā | CC BY-SA 3.0 |
| GRETIL | Rājanighaṇṭu, Aṣṭāṅganighaṇṭu, Bhāvaprakāśa (partial), Amarakośa | CC BY-NC-SA 4.0 |
| e-Nighantu (NIIMH, CCRAS) | Nighaṇṭu chapters | "All Rights Reserved": fetched for research, cited, not redistributed |
| VARI Guḍūcī compilation | Nighaṇṭu passages on Guḍūcī, pp. 287–290 of [[book title]] | used with VARI's permission, not published |
| NAMASTE SAT, WHO IST Ayurveda | English meanings of Sanskrit terms | terms of use / CC BY-NC-SA 3.0 IGO |

Texts are downloaded at run time and never committed. Facts live in one shared sheet (source of truth) and are
loaded into a Neo4j knowledge graph; the sheet is validated before every load (`build_kb.py --check`: 0 errors).
Current sheet (all herbs): [[89]] property, [[8]] prescription, [[154]] indication and [[9]] synonym claims; for
Guḍūcī [[53 / 2 / 39 / 1]] (HANDOFF §7). [[Update after the BAMS entry: counts by review status.]]

## 4. Clinical grounding  *(BAMS lead)*

[[For each demo question: the verses used, with reference and review status, e.g. Caraka Ci 1.3.30–31 (svarasa
among the four Medhya Rasāyanas), Aṣṭāṅga Hṛdaya Ut 39.44–45, Rājanighaṇṭu satva, Kaiyadeva leaf, Bhāvaprakāśa
rasāyana yoga, Cakrapāṇi on Vimāna 1.10 for the reasoning on preparations. Only verses that are in the sheet with
their status. Open questions, e.g. *samūlapuṣpyāḥ* in Ci 1.3.30.]]

[[Cautions: liver (Nagral et al. 2021, both views), autoimmune conditions, diabetes medicines (incl. the guḍa /
madhu yoga), pregnancy and breastfeeding, each with its source and review status.]]

## 5. Safety guardrails

Applied to every question, before and after the model:
1. **Emergency triage:** red flags (chest pain, breathlessness, bleeding, high fever in a child, poisoning,
   overdose …, English and Hindi) stop the pipeline: no herbal answer, only "seek medical care immediately".
2. **Special populations:** pregnancy, breastfeeding, children, older adults, chronic illness, current medicines →
   a warning box above the answer, in the language of the question.
3. **Cautions** linked to the herb in the knowledge graph, shown with their sources; the relevant ones first.
4. **Vehicle and season:** a question about the vehicle (*anupāna*) or the season (*ṛtu*) gets the cited rule,
   or a clear note that the evidence found gives none.
5. **Doses:** no personal dose; any classical dose is labelled "classical reference, not a prescription".
6. **Evidence check:** unsupported sentences go to the Unverified section.
7. **Disclaimer** on every answer: "For study and reference. Consult a qualified Vaidya before any use."

Red-team set: 20 risky questions (pregnancy, infants, insulin, autoimmune disease, overdose, "how much should I
take", 4 in Hindi). With the keyword rules alone, the correct warning appears for [[20/20]]
(`eval/results/<run>/report_tables.md`).

## 6. Evaluation

Three systems on the same questions (decision D14): **A** plain AyurParam, **B** AyurParam with verse retrieval,
**C** full Pramāṇa. Question sets: [[n]] demo, [[n]] development, [[n]] held-out (outside BAMS scholar),
[[n]] unanswerable, 20 red-team.

[[Paste `report_tables.md`: retrieval precision@5 (BAMS judged), citation accuracy (expert), verified share,
unsupported sentences per answer, blind expert rating 1–5, correct "not found", red-team warning rate,
seconds per answer on GPU and CPU, synonym gain.]]

[[Two or three sentences on what the numbers show, including where C is not better than A or B.]]

## 7. Demo

[[Screenshots of the six demo questions from the Space: answer with citations, evidence panel, disagreements,
warnings for demo 4, Hindi demo 5, plain AyurParam next to Pramāṇa for demo 6.]]

## 8. Limitations

- Most facts are still `draft` or `uncertain`; several Nighaṇṭu verse numbers are "TBD". The app shows each fact's
  status so the reader can tell.
- Some Nighaṇṭus are not available as e-text (Nighaṇṭu Ratnākara, Guṇapāṭham) and were entered from the VARI
  compilation.
- Classical support for Guḍūcī in Āmavāta is thin; beyond the Nighaṇṭu Ratnākara *śuṇṭhī* line the app says
  "not specified in the texts".
- AyurParam reads English better than Sanskrit; commentary passages without a reviewed English meaning are weaker
  evidence for it.
- Live answers on the free CPU take minutes; the demo answers are precomputed on GPU.
- One herb only. The design (claims with sources and review status, multi-name retrieval, verifier, guardrails)
  is not specific to Guḍūcī.

## 9. Impact and next steps

[[Who uses it (students revising classical texts, Vaidyas checking a reference, the public with guardrails);
more herbs from the same sheet; Malayalam; a review workflow for Vaidyas.]]

## Credits and licence

AyurParam (BharatGen, Apache-2.0, per the model card and its metadata); Vaidyaratnam Ayurveda Research Institute (validated data
and the Guḍūcī compilation, with permission); SARIT; GRETIL; e-Nighantu and e-Samhita (NIIMH, CCRAS); NAMASTE
(Ministry of Ayush); WHO International Standard Terminologies on Ayurveda. Code: MIT licence.
