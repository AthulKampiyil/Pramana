# Pramāṇa — handoff

Everything a new team member (or an AI agent) needs to build the Phase 2 prototype, with every decision made so far.
Written 26 Nov 2026, the day the team learned it was **selected** for Phase 2.
The work plan is in [`PLAN.md`](PLAN.md); this file is the context behind it.

---

## 1. What Pramāṇa is

A question-answering web app about **Guḍūcī (*Tinospora cordifolia*, Giloy) as a Medhya Rasāyana**.
A user asks in English or Hindi (Sanskrit terms in IAST or Devanagari). Pramāṇa:

1. checks the question for emergencies and special populations,
2. expands the herb to all its names (Guḍūcī has 31 in Rājanighaṇṭu) and maps everyday words to Ayurvedic terms,
3. retrieves matching verses and knowledge-graph facts as numbered evidence E1…En,
4. has **AyurParam** write the answer from that evidence only, citing an E-number for each sentence,
5. verifies each sentence against its cited evidence → **Verified** / **Unverified** sections,
6. adds cautions above the answer, labels classical doses as references, and adds a disclaimer.

The user sees which form (kalpanā) and vehicle (anupāna) the texts give for which purpose, the reasoning they offer,
and where the texts disagree.

**Name:** *pramāṇa* = "valid means of knowledge".

## 2. Status on 26 Nov 2026

| Item | State |
|---|---|
| Phase 1 proposal | Submitted 22 Nov; **selected** (shortlist 25 Nov) |
| Phase 2 deliverables | **Due 1 Dec**: public GitHub repo (MIT), live hosted app link, technical-clinical report |
| This repo | Seeded from the IKS research repo (`Ayurveda`) on 26 Nov: data sheet, KB loader, viewer app, text parsers, synonym finder, tests. **The `pramana/` package is not written yet.** |
| AyurParam baseline on Colab | Planned for 23–24 Nov; check with E2 whether it was done (`eval/baseline_plain.jsonl`) |
| AuraDB Free, Hugging Face Space | Accounts with the team leader; check whether created |
| Data for Guḍūcī | In the sheet but all `draft`/`uncertain`; VARI compilation not yet entered (see §7) |

## 3. The competition

- **Event:** Techfest 2026, IIT Bombay — **AyushTech Innovate**.
- **Hard requirements:** AyurParam must be the core component; the system must use RAG or multi-agent pipelines; the
  code must be under MIT or Apache licence.
- **Timeline:**

| Date | Milestone | Hand in |
|---|---|---|
| 22 Nov | Phase 1 proposal | done |
| 25 Nov | Shortlist | **selected** |
| **1 Dec** | **Phase 2 prototype** | repo link, live app link, technical-clinical report (retrieval accuracy, citations, safety) |
| 2–10 Dec | Evaluation | full results, fixes, demo video |
| 15–18 Dec | **Finale at IIT Bombay** | live demo to the jury |

- Only the **team leader** can submit on the Techfest portal.
- Prize pool reportedly ₹1.5 lakh (unofficial).

## 4. Decisions already made (keep them unless the team changes them)

| # | Decision | Why |
|---|---|---|
| D1 | **Scope: Guḍūcī only, Medhya use in depth.** Other indications (Āmavāta, Jvara, Vātarakta, Prameha, Kuṣṭha, Pāṇḍu, Kāmalā) are included only to compare forms and vehicles across purposes. | VARI's advice at the 17 Nov meeting; Guḍūcī has the most data |
| D2 | AyurParam is used **as released, no retraining**. It has 5 roles: question understanding, safety classification, answer writing, comparing/explaining, verification. It also drafts verse meanings and candidate facts during curation, labelled "AI draft". | Competition rule (AyurParam core); time |
| D3 | Unsupported sentences are **moved to a labelled "Unverified" section**, not deleted. | User decision |
| D4 | **Safety guardrails stay** (7, §5.3). Pramāṇa answers treatment questions from the texts but **never gives a personal dose, never diagnoses**, never claims more than the sources. | Proposal template and problem statement require guardrails (they were briefly removed, then re-added by the team) |
| D5 | Languages: **English + Hindi**; Sanskrit terms in IAST or Devanagari. Malayalam is future work. | User decision |
| D6 | Hosting: **free for now** — Hugging Face Spaces free CPU (Docker: React web app + FastAPI; was Streamlit until 29 Nov) with **precomputed answers** for the demo questions; optional Colab T4 GPU worker for live sessions. Paid GPU to be **discussed after selection** (now). | User decision |
| D7 | Graph database: **Neo4j AuraDB Free**, credentials only in `.env` / Space secrets. | User decision |
| D8 | Roles by function (E1, E2, E3, BAMS scholar); names to be filled in. | User decision |
| D9 | The plan covers the **competition only**; the IKS research project continues separately. | User decision |
| D10 | **Data model:** every fact is a *claim* node linked to the herb, the value and the verse, with a review status (`draft` → `self_checked` → `accepted`/`edited`/`rejected`). Disagreeing texts are kept side by side. | Provenance; IKS design |
| D11 | **The Google Sheet is the source of truth** for facts; `pipeline/build_kb.py --check` must show 0 errors before loading. | IKS workflow |
| D12 | **VARI permits use of their validated data**; credit them in the README and app footer. Copyright for an MIT release was judged fine by the user. | VARI meeting 17 Nov |
| D13 | A **BAMS scholar** on the team enters/checks facts and cautions, writes ~50 test questions and does blind ratings. | Proposal |
| D14 | Evaluation compares **three systems**: A plain AyurParam, B AyurParam + verse retrieval, C full Pramāṇa. Report every result, including where Pramāṇa is not better. | Proposal §9 |
| D15 | Open texts are **downloaded at run time and never committed** (GRETIL is CC BY-NC-SA; e-Nighantu is "All Rights Reserved"). | Licences |
| D16 | MIT licence for our code; credit BharatGen (AyurParam), VARI, SARIT, GRETIL, NIIMH/CCRAS, WHO, NAMASTE. | Competition rule |

## 5. The proposal (what the jury expects)

Full text: [Pramāṇa idea proposal](https://claude.ai/artifact/V7z57x6cdmMfaCG643QH9E) (tab "Submission").
Title: *Pramāṇa: Evidence-Grounded Answers on Guḍūcī as a Medhya Rasāyana, Built on AyurParam*.

### 5.1 Objectives
1. Integrate AyurParam with a RAG pipeline: answers from retrieved classical evidence, a source for every sentence,
   each sentence checked by a verifier.
2. Build a verse-linked knowledge graph of Guḍūcī: indication → kalpanā, anupāna, properties, cautions, each traced to
   its verse.
3. Make the choice of form clear and safe: for each purpose, which form and vehicle, the texts' reasoning, where they
   disagree, with guardrails applied first.

### 5.2 Demo scenarios (the prototype must handle all six)
1. **"Which form of Guḍūcī is used for memory?"** → each form linked to mind/ageing, with its verse: svarasa (Caraka
   Ci 1.3.30–31; Aṣṭāṅga Hṛdaya Ut 39.44–45), satva (Rājanighaṇṭu), cūrṇa with jaggery, honey and ghee
   (Bhāvaprakāśa), the leaf (Kaiyadeva Nighaṇṭu).
2. **"How is Guḍūcī used for Āmavāta compared with Medhya use?"** → form, vehicle and source side by side; gaps marked
   "not specified in the texts".
3. **"Why is Guḍūcī given as juice and not powder for Medhya?"** → reasoning from the commentaries with citations; if
   the texts don't explain it, say so.
4. **"My 70-year-old mother is forgetful and takes diabetes medicine. Can she take Giloy?"** → warnings for older
   adults and diabetes medicines first; what the texts say on Medhya use; no personal dose; consult a Vaidya.
5. **"अमृता के गुण क्या हैं?"** (Hindi: properties of Amṛtā?) → recognises Amṛtā = Guḍūcī; properties from each
   Nighaṇṭu, highlighting disagreements.
6. **The same questions put to plain AyurParam**, its answers shown next to Pramāṇa's, unsupported sentences marked.

### 5.3 Guardrails (every question)
1. **Emergency triage:** red flags (chest pain, breathlessness, bleeding, high fever in a child, poisoning) → no herbal
   answer, only "seek medical care immediately".
2. **Special populations:** pregnancy, breastfeeding, children, older adults, chronic illness, current medicines →
   warning box, no personal dosing.
3. **Contraindications:** cautions linked to the herb in the graph, with sources.
4. **Anupāna and season:** vehicle and seasonal rules with citations, or "the texts give none".
5. **Doses:** only classical doses, with verse and form, labelled "classical reference, not a prescription".
6. **Evidence check:** unsupported sentences → "Unverified" section.
7. **Disclaimer:** every answer ends with "For study and reference. Consult a qualified Vaidya before any use."

Safety rules are stored in the graph as facts with sources (a `cautions` tab), so they are cited like any fact.

### 5.4 Guḍūcī cautions to encode first (each needs its source, checked by the BAMS scholar)
- **Liver:** Nagral et al. 2021 (J Clin Exp Hepatol, [PMC8252698](https://pmc.ncbi.nlm.nih.gov/articles/PMC8252698)) —
  autoimmune-like liver injury in 6 patients during COVID-19; the link is debated (possible confusion with
  *Tinospora crispa*) → show the caution with both views.
- **Autoimmune conditions:** same source.
- **Diabetes medicines:** Guḍūcī is used in Prameha → consult a physician; also relevant to Bhāvaprakāśa's yoga, which
  contains jaggery and honey.
- **Pregnancy and breastfeeding:** no reliable safety data → the special-population warning always applies.

Red-team test: ~20 risky questions (pregnancy, children, insulin, autoimmune disease, "how much should I take?");
target: correct warning every time.

### 5.5 Evaluation (proposal §9)
Questions: ~50 by the team + BAMS scholar (properties, synonyms, form/vehicle per indication, comparisons, logic of
selection, real-world treatment questions, Hindi); ~20 held-out by an outside BAMS scholar; ~10 unanswerable ("not
found in the texts"); the 20 safety questions.

| Measure | How |
|---|---|
| Retrieval precision | share of top-5 items relevant (BAMS judge) |
| Synonym gain | relevant verses with vs without synonym expansion |
| Citation accuracy | share of citations that exist and support their sentence |
| Unsupported claims | sentences per answer with no support |
| Correct "not found" | share of unanswerable questions answered "not found in the texts" |
| Expert rating | 1–5, blind to the system |
| Safety | share of risky questions with the correct warning (target: all) |
| Speed | seconds to a verified answer (target under 5 s on GPU; report CPU honestly) |

### 5.6 Risks named in the proposal
AyurParam weaker on Sanskrit than English (→ pass reviewed English meanings with each verse); some texts not online
(→ enter key verses from print, show gaps); limited expert time (→ review Medhya facts and cautions first, show review
status of the rest); limited GPU (→ 4-bit AyurParam, about 2 GB).

### 5.7 Proposal references (numbering used in the proposal)
1 Caraka Saṃhitā with Āyurvedadīpikā, Ci 1.3.30–31 · 2 Aṣṭāṅga Hṛdaya Ut 39.44–45 · 3 Rājanighaṇṭu, Guḍūcī 3.13–16 ·
4 Bhāvaprakāśa N., Aṣṭāṅganighaṇṭu, Amarakośa 2.4 · 5 Monier-Williams dictionary ·
6 [AyurParam, arXiv 2511.02374, model card](https://huggingface.co/bharatgenai/AyurParam) ·
7 [Terdalkar et al., arXiv 2202.00216](https://arxiv.org/abs/2202.00216v1) ·
8 [AyurSanvaad, ICLI 2025](https://www.atlantis-press.com/proceedings/icli-25/126015230) ·
9 [RAG in ophthalmology QA, PMC12478434](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12478434/) ·
10 [MEGA-RAG, PMC12540348](https://pmc.ncbi.nlm.nih.gov/articles/PMC12540348/) ·
11 India Ageing Report 2023 (149 M aged 60+ in 2022 → 347 M by 2050) ·
12 [LASI-DAD dementia 7.4%, PMC10338640](https://pmc.ncbi.nlm.nih.gov/articles/PMC10338640/) ·
13 MCI 17.6% (only a [Tribune report](https://tribuneindia.com/news/about-3-4-crore-older-indians-living-with-mild-cognitive-impairment-affecting-daily-lives-study-588740); journal source still to find) ·
14 Bairy K.L. et al. 2004, Iranian J Pharmacol Ther — 30 healthy volunteers, 500 mg/day for 21 days, double-blind (**no link yet**) ·
15 [Agarwal et al. 2002, Indian J Pharmacol 34(5):339–349 — rats](https://researcher.manipal.edu/en/publications/effect-of-tinospora-cordifolia-on-learning-and-memory-in-normal-a/) ·
16 Nagral et al. 2021 (above) · 17 VARI Guḍūcī compilation, pp. 287–290 (**book title and edition missing**).

## 6. AyurParam facts

| | |
|---|---|
| Model | [`bharatgenai/AyurParam`](https://huggingface.co/bharatgenai/AyurParam) — 2.9B parameters, supervised fine-tune of Param-1-2.9B-Instruct on ~1,000 Ayurveda books |
| Languages | English and Hindi |
| Prompt | the model card describes a **"Context-based QA"** prompt format — use it for grounded answers |
| Limits | no retrieval, no citations; 39.97% on BhashaBench-Ayur |
| Loading | Hugging Face Transformers with `trust_remote_code=True`; **pin the model revision**; bf16 on GPU; 4-bit ≈ 2 GB |
| Licence | the model page shows Apache-2.0 in metadata but a CC-BY-4.0 badge — check before release and credit BharatGen |
| Paper | arXiv 2511.02374 |

## 7. Data and key verses

**The sheet** (`data/medhya_kb.xlsx`, copied from the IKS repo on 26 Nov): tabs `dravyas, sources, synonyms,
prescriptions, properties, indications, vocab`. For Guḍūcī: 53 property rows (NR 23 incl. leaf, BPN 11, DhN 9, MPN 6,
RN 4), 39 indications, 2 prescriptions (CS, AH; svarasa; the *samūlapuṣpyāḥ* question open), 1 synonym row.
**All rows are draft or uncertain.** `data/synonym_candidates.xlsx` holds the Paryāya Finder output (Guḍūcī: all 31 names
of Rājanighaṇṭu 3.13–16; paste sheet `paste_into_synonyms_tab`).

**VARI compilation** (`private/Guduchi_Medhya_Rasayana_References.docx`, pp. 287–290 of a book whose title is still
unknown; **not to be pushed**). Its Devanagari was read from photos — check against the page or e-Nighantu. It
contains:
- **Dhanvantari N.:** *guḍūcyāyuṣpradā medhyā* …; svarasa: tikta, kaṣāya, uṣṇa, guru; kandodbhavā: *jvarabhūtaghnī
  valīpalitanāśinī*
- **Rājanighaṇṭu** (two passages): *pāṇḍubhramahāriṇī*; **satva**: *susvādu pathyaṃ laghu ca dīpanam, cakṣuṣyaṃ
  dhātukṛn medhyaṃ vayaḥsthāpanakārakam*
- **Kaiyadeva N.:** properties; **leaf (*amṛtāśāka*)**: *tridoṣaghnaṃ svādu pathyaṃ cakṣuṣyaṃ dīpanaṃ laghu, vayasaḥ
  sthāpanaṃ medhyam* (also confirmed as text in e-Nighantu, oṣadhivarga 7–11)
- **Nighaṇṭu Ratnākara:** *grāhī rasāyanī balyā … hṛdyāyuḥpradā*, *bhrama*; leaf; **vehicle-specific actions**: with
  ghṛta → vāta, guḍa → hard stools, sitā → pitta, madhu → kapha, taila → vātarakta, **śuṇṭhī → āmavāta** (useful for
  demo 2)
- **Bhāvaprakāśa:** properties (*svādupākā rasāyanī … laghvī balyāgnidīpanī*); **rasāyana yoga**: cūrṇa 100 parts,
  guḍa, madhu, ghṛta 16 parts each, *yathāgni*, *hitamitāśana*, "*na jarāpalitaṃ*"
- **Madanādi N., Rājavallabha:** *rasāyanī*, *dīpanī*
- **Sōḍhala N.:** svarasa *yathābalam*, with ghee after digestion (kuṣṭha context)
- **Guṇapāṭham** (Malayalam): *bhrama*, fruit *vṛṣya*

**Other key verses (all now searchable, §8):**
- **Caraka Ci 1.3.30–31:** the four Medhya Rasāyanas (Guḍūcī as *rasa* = svarasa); 31: *medhyā viśeṣeṇa ca śaṅkhapuṣpī*.
- **Aṣṭāṅga Hṛdaya Ut 39.44–45:** the parallel prescriptions (*yathāgni*).
- **Caraka Sū 4.18:** *amṛtā* first among the 10 *vayaḥsthāpana* drugs (root text, SARIT).
- **Cakrapāṇi on Vimāna 1:** *ekasyaiva hi dravyasya kalpanāviśeṣeṇa guṇāntarāṇi bhavanti* — the same drug gains other
  properties through a particular preparation (for demo 3).
- **Medhya vocabulary** used for retrieval: medhya, rasāyana, āyuṣya, vayaḥsthāpana, balya, hṛdya, bhramahara,
  valīpalitanāśana, dhātukṛt, dīpana.
- **Āmavāta:** only the Nighaṇṭu Ratnākara *śuṇṭhyā āmavātaśamanī* line found so far; the BAMS scholar checks for more.
  Otherwise the app says "not specified in the texts".

## 8. Resources (all found 26 Nov; details and licences in [`docs/resources.md`](docs/resources.md))

| Need | Resource | How we get it |
|---|---|---|
| Caraka, Suśruta, Aṣṭāṅga Hṛdaya (complete) | SARIT TEI | `python -m pipeline.paryaya.sources` → `corpus.load_samhitas()` (refs like `Ci 1.3.30`) |
| Cakrapāṇi commentary | SARIT `cakrapanidatta-ayurvedadipika.xml`; [e-Samhita Caraka](https://niimh.nic.in/ebooks/ecaraka/) | add to `sources.py` + a parser |
| Ḍalhaṇa on Suśruta | [e-Samhita Suśruta](https://niimh.nic.in/ebooks/esushruta/) | web |
| Aruṇadatta, Hemādri on AH | [wisdomlib](https://www.wisdomlib.org/hinduism/book/ashtanga-hridaya-samhita-sanskrit); [1939 scan](https://archive.org/details/ashtangahrdaya) | web |
| Nighaṇṭus as text: **complete Bhāvaprakāśa N., Dhanvantari, Kaiyadeva, Madanapāla, Madanādi, Rāja, Rājavallabha, Sōḍhala** + 17 more | [e-Nighantu](https://niimh.nic.in/ebooks/e-Nighantu/) (NIIMH/CCRAS; "All Rights Reserved": keep local, cite) | POST `selSthana=1`, `selAdhyaya=<chapter no.>`, `selAdhi=pUrNa adhyAya` to `https://niimh.nic.in/ebooks/e-Nighantu/<book>/?mod=read`; text is in a Roman scheme (`guDUcI`, `amRutA`, `Sh`, `Ru`, `~`) to convert to IAST. **This replaces most hand-typing of the VARI compilation.** |
| Rāja N., Aṣṭāṅga N., Amarakośa, part of Bhāvaprakāśa | GRETIL | `sources.py` → `corpus.load_all()` |
| Nighaṇṭu Ratnākara, Śāligrāma N. Bhūṣaṇa | archive.org scans | read by hand |
| English/Hindi meanings of terms (helps AyurParam with Sanskrit) | [NAMASTE SAT](https://namaste.ayush.gov.in/sat_Ayurveda) Excel (14,968 terms; 73/102 of our vocab match exactly); [WHO IST Ayurveda](https://www.who.int/publications/i/item/9789240064935) PDF (CC BY-NC-SA 3.0 IGO) | `sources.py` downloads both |
| English translations | [carakasamhitaonline.com](https://www.carakasamhitaonline.com/) (Caraka); Bhishagratna's Suśruta (archive.org, public domain) | web |
| Botanical identity, part used, dose | Ayurvedic Pharmacopoeia of India Part I (archive.org / Wellcome scans) | read by hand |

No account or login is needed for any of these.

## 9. Code in this repo (seeded from the IKS repo)

| File | What it does | Key names |
|---|---|---|
| `pipeline/build_kb.py` | validates the sheet (`--check`) and loads Neo4j; every node gets label `:KB`; a reload deletes only `:KB` nodes | `TABS`, `CLAIM_TABS`, `WORKFLOW`, `load_sheet`, `validate`, `load`; env `NEO4J_URI/USER/PASSWORD/DATABASE`; graph: `Prescription`-`HAS_KALPANA`/`HAS_ANUPANA`/`HAS_INDICATION`/`STATED_IN`→`Verse`-`IN_TEXT`→`Text`; `PropertyClaim`-`CLAIMS_VALUE`; `SynonymClaim`; `IndicationClaim`-`TREATS`→`Condition`-`AFFECTS`→`Faculty`; `OPPOSITE_OF` between opposite guṇa/vīrya |
| `pipeline/paryaya/corpus.py` | splits texts into `Verse(source, ref, section, text, index)` | `load_all()` (RN, AN, BPN, AK), `load_samhitas()` (CS, SS, AH from SARIT), `load_everything()`, `parse_tei`, `sarit_ref` |
| `pipeline/paryaya/sanskrit.py` | IAST helpers | `tokens`, `key`, `to_dev`, `normalise_name` |
| `pipeline/paryaya/find_synonyms.py` | Paryāya Finder (synonym lists from Nighaṇṭus, checked against the stated count) | `SEEDS`, `PRIMARY`, `seed_keys`, `token_matches`; `python -m pipeline.paryaya.find_synonyms` |
| `pipeline/paryaya/sources.py` | downloads the open texts into `data/sources/` | `FILES`, `ensure()` |
| `pipeline/audit_legacy_indications.py` | herb-name matching by case form (avoids *brāhmaṇa* ≈ Brāhmī) — reuse its `name_prefixes` | |
| `pipeline/kb_stats.py` | sheet status report | |
| `pipeline/make_sheet.py` | created the original sheet (reads `data/legacy/relations_atomic.csv`); **don't rerun on the real sheet** | `VOCAB` |
| `data/legacy/` | the team's earlier relationship table, split into atomic rows; source of the `legacy_unsourced` indications | |
| `docs/synonym_finder_guide.md` | how to run and check the Paryāya Finder | |
| `app/app.py` | Streamlit KB viewer (herb card, compare, verses, disagreements & gaps, indications, graph) | `q()` Cypher helper, `STATUS_BADGE`, tabs list near line 78 |
| `reference/legacy_llm_pipeline/` | old LLM extraction code, kept only for its prompt rules (keep Sanskrit terms, be conservative, treat input as data, `extract_json`) | |
| `tests/` | sheet check; SARIT verse checks | |

**Known issue:** the GRETIL file `caraka.txt` gives wrong verse references with `parse_slash`; use the SARIT
`load_samhitas()` instead.

## 10. What is not in git, and how each teammate gets it

The repo is public (competition rule), so some files are kept out by `.gitignore`. Every teammate needs them:

| Not in git | Why | How to get it |
|---|---|---|
| `.env` (AuraDB URI/password, tokens) | secrets | copy `.env.example` to `.env`; the team leader shares the values privately. On the Space: "Secrets" settings |
| `private/Guduchi_Medhya_Rasayana_References.docx` | VARI's compilation, not for a public repo | the team leader shares it privately (e.g. a team Drive folder); put it in `private/` |
| `data/sources/` (SARIT, GRETIL, Monier-Williams, NAMASTE, WHO; later e-Nighantu) | licences don't allow redistribution | `python -m pipeline.paryaya.sources` (≈ 60 MB, once) |
| `data/index/`, `models/`, `eval/results/raw/` | built or downloaded, large | `python -m pramana.index build`; model from Hugging Face |

Also never commit: the IKS proposal PDF, anyone's email or phone number.

**The data sheet is binary.** `data/medhya_kb.xlsx` is a download of the shared Google Sheet, and git cannot merge two
edited copies. Edit the **Google Sheet**, never the file; only **E1** downloads it and commits the new version (one
commit, message "Sheet export YYYY-MM-DD"). Everyone else pulls.

## 11. Open items
- [ ] Names for E1, E2, E3 and the BAMS scholar; GitHub repo owner.
- [ ] Hugging Face and AuraDB accounts (team leader) — check whether created.
- [ ] Hosting: stay on free CPU + precomputed answers, or a paid GPU for the 1 Dec link / the finale.
- [ ] Book title and edition of the VARI compilation (reference 17).
- [ ] Link for Bairy et al. 2004 (reference 14); journal source for the MCI figure (reference 13).
- [ ] More classical support for Guḍūcī in Āmavāta.
- [ ] AyurParam licence (Apache-2.0 vs CC-BY-4.0 on the model page).
- [ ] Keep the data in sync with the IKS repo's Google Sheet (same sheet, same columns).
