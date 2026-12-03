# NIIMH e-Nighantu Bhāvaprakāśa Nighaṇṭu: review for Pramāṇa

_1 Dec 2026. Read-only investigation. The site was read into memory with standard-library requests and the project's
own `pramana.enighantu` helpers; **nothing was saved** (`data/sources/enighantu/` does not exist). No code, Excel,
source or configuration file was changed._

**Evidence labels**
- **[C] Confirmed:** observed on the live site, in `data/sources/bhavaprakasa.txt`, or in `data/medhya_kb.xlsx`.
- **[D] Documented:** stated in project docs or on the site's own pages.
- **[A] Assumption or interpretation.**
- **[BAMS]** Ayurveda interpretation for review by the clinical lead, Dr. Bindhya Saju.

---

## 1. Executive summary

- **The complete text is there.** e-Nighantu has the full Bhāvaprakāśa Nighaṇṭu: 24 chapters, with the Guḍūcyādivarga
  at 261 verses and 122 plant entries [C]. GRETIL has only 3 chapters, and its Guḍūcyādi stops at verse 54.
- **The site itself numbers the Guḍūcī entry as verses 1–9 of the Guḍūcyādivarga** ("guDUcI (1-9)") [C]:
  - 1–5 origin story
  - 6–7 synonyms
  - 8–9 properties and indications
  - GRETIL has the same material as 1–10.
- **The wording is nearly identical to GRETIL.** There are 2 real differences in wording (*vṛto/hṛto*,
  *-dīpanī/-dīpinī*) and 1 spelling difference (*vayasthā/vayaḥsthā*); the rest is word spacing and encoding.
- **All 23 BPN Guḍūcī rows in the sheet** (11 properties, 12 indications) **find their wording in verses 8–9** [C].
  Eleven of them depend on how a word or compound is read, which needs the clinical lead [BAMS]. Every row still says
  "verse no. TBD".
- **No edition is stated** anywhere on the site [C]. The site dates from 2012 (Preface and Foreword) [C], so it
  **can't be based on the 2021 Singh & Bishnoi printing**. Its Yaṣṭīmadhu numbering (128–129) also differs from the
  sheet's (143–145) [C].
- **Licence:** "Copyright © … CCRAS … All Rights Reserved" still appears on every page [C]. No terms of use and no
  grant of reuse rights.
- **The current fetcher can support BPN** with a one-line `BOOKS` entry. Five parsing or conversion issues should be
  fixed first (§8).

---

## 2. Website structure and accessibility

| Aspect | Finding |
|---|---|
| URL | `https://niimh.nic.in/ebooks/e-Nighantu/bhavaprakashanighantu/?mod=read` loads with a plain GET (HTTP 200, Apache, PHP 8.3) [C] |
| Navigation | One HTML form. Dropdowns: `scriptName` (output script), `selSthana` (section; only one: *bhāvaprakāśa-pūrvakhaṇḍa-miśraprakaraṇa*), `selAdhyaya` (chapter), `selAdhi` (plant entry within the chapter, labelled with its verse range, e.g. "guDUcI (1-9)", "tAmbUlavallI (10)"). First/previous/next/last buttons re-submit the form [C] |
| Other views | `?mod=about` (title only), `?mod=abbr` (citation abbreviations, e.g. "bhA. pra. ni. guDUcyAdi."), `?mod=adhi` (contents by entry), `?mod=search` (search in *mūlam* or *vyākhyā*) [C] |
| Chapters (24) | 1 miśra · 2 harītakyādi · 3 karpūrādi · **4 guḍūcyādi** · 5 puṣpa · 6 vaṭādi · 7 āmrādiphala · 8 dhātūpadhāturasoparasaratnoparatnaviṣopaviṣādi · 9 dhānya · 10 śāka · 11 māṃsa · 12 kṛtānna · 13 vāri · 14 dugdha · 15 dadhi · 16 takra · 17 navanīta · 18 ghṛta · 19 mūtra · 20 taila · 21 sandhāna · 22 madhu · 23 ikṣu · 24 anekārthanāma [C] |
| Complete? | All 24 chapters are present and return verses [C]. I haven't checked the count against a printed edition |
| How verses appear | Each word sits in a hidden `<div id="sloka_trans_N">` in a Roman input scheme (e.g. `guDUcI`, `amRutA`). JavaScript on the page converts the words to the chosen script. Half-lines end with `|`, verses with `||N||`. Each plant entry has a heading `<div id="adhikranaTitle">` [C] |
| Language and script | **Sanskrit only** (no Hindi or English translation seen). Scripts offered: Devanagari, Telugu, Malayalam, Tamil, Gujarati, Kannada, Bengali, Gurmukhi, IAST ("DIACRITICAL"), Phonetic. **The server sends the same Roman text whichever script is chosen**; the conversion happens in the browser [C] |
| Commentary and footnotes | The page has "vyākhyā" and "footnote" checkboxes, both ticked by default, and search can cover *vyākhyā*. **No commentary or footnote text appeared** in the Guḍūcyādivarga page with either setting (same 3,064 word elements) [C]. The contents view lists a "vyākhyā" item that I didn't open |
| Structured data | No API, JSON or AJAX calls. Plain HTML pages generated on the server [C] |
| Can pages be fetched reproducibly? | Yes. A POST with `selSthana=1&selAdhyaya=4` returns the whole chapter (about 666 KB, about 1 s). Two repeat requests gave identical results (261 verses) [C]. No cookie or session is set, there are no rate-limit headers, and `robots.txt` says `User-agent: * / Allow: /` [C] |

---

## 3. Complete Guḍūcī verse extraction

**Location:** e-Nighantu, Bhāvaprakāśanighaṇṭu, *bhāvaprakāśa-pūrvakhaṇḍa-miśraprakaraṇa*, chapter **4. guḍūcyādivarga**,
entry **guḍūcī**, verses **1–9** (the site's label: "guDUcI (1-9)") [C]. Site citation abbreviation: "bhA. pra. ni.
guDUcyAdi." [C]

### 3a. As the server sends it (the site's Roman scheme, unchanged) [C]
```
6  guDUcI nAmAni- guDUcI madhuparNI syAdamRutA~amRutavallarI | chinnA chinnaruhA chinnodbhavA vatsAdanIti ca ||6||
7  jIvantI tantrikA somA somavallI ca kuNDalI | cakralakShaNikA dhIrA vishalyA ca rasAyanI | candrahAsA vayasthA ca maNDalI devanirmitA ||7||
8  guDUcI kaTukA tiktA svAdupAkA rasAyanI | saMgrAhiNI kaShAyoShNA laghvI balyA~agnidIpanI | doShatrayAmatRuDdAhamehakAsAMshca pANDutAm ||8||
9  kAmalAkuShThavAtAsrajvarakRumivamInharet | pramehashvAsakAsArshaHkRucchrahRudrogavAtanut ||9||
```

### 3b. IAST (converted with the project's `to_iast`) [C]
| v. | Text |
|---|---|
| 1 | atha laṅgkeśvaro¹ mānī rāvaṇo rākṣasādhipaḥ \| rāmapatnīṃ balātsītāṃ jahāra madanāturaḥ |
| 2 | tatastaṃ balavān rāmo ripuṃ jāyāpahāriṇam \| vṛto vānarasainyena jaghāna raṇamūrdhani |
| 3 | hate tasminsurārātau rāvaṇe balagarvite \| devarājaḥ sahasrākṣaḥ parituṣṭaśca rāghave |
| 4 | tatra ye vānarāḥ kecidrākṣasairnihatā raṇe \| tānindro jīvayāmāsa saṃsicyāmṛtavṛṣṭibhiḥ |
| 5 | tato yeṣu pradeśeṣu kapigātrātparicyutāḥ \| pīyūṣabindavaḥ petustebhyo jātā guḍūcikā |
| 6 | *guḍūcī nāmāni-*² guḍūcī madhuparṇī syādamṛtā'amṛtavallarī³ \| chinnā chinnaruhā chinnodbhavā vatsādanīti ca |
| 7 | jīvantī tantrikā somā somavallī ca kuṇḍalī \| cakralakṣaṇikā dhīrā viśalyā ca rasāyanī \| candrahāsā vayasthā ca maṇḍalī devanirmitā |
| 8 | guḍūcī kaṭukā tiktā svādupākā rasāyanī \| saṃgrāhiṇī kaṣāyoṣṇā laghvī balyā'agnidīpanī³ \| doṣatrayāmatṛḍdāhamehakāsāṃśca pāṇḍutām |
| 9 | kāmalākuṣṭhavātāsrajvarakṛmivamīnharet \| pramehaśvāsakāsārśaḥkṛcchrahṛdrogavātanut |

¹ The site sends `la~gkeshvaro`. The project's converter turns `~` before `g` into `ṅ` and keeps the `g`, so
"laṅgk-" is probably a conversion artifact, not the site's reading (§8) [A].
² `guḍūcī nāmāni-` ("names of Guḍūcī") is an editorial label the site puts inside verse 6. It isn't verse text [A].
³ The site writes `~` between *ā* and *a* as an avagraha. The converter outputs `ā'a` [C]. The intended reading is
probably *amṛtā'mṛtavallarī* and *balyā'gnidīpanī* [A].

### 3c. Devanagari (**converted by us** from the IAST above with `indic_transliteration`; not copied from the screen)
| v. | Text |
|---|---|
| 6 | गुडूची मधुपर्णी स्यादमृताऽअमृतवल्लरी । छिन्ना छिन्नरुहा छिन्नोद्भवा वत्सादनीति च |
| 7 | जीवन्ती तन्त्रिका सोमा सोमवल्ली च कुण्डली । चक्रलक्षणिका धीरा विशल्या च रसायनी । चन्द्रहासा वयस्था च मण्डली देवनिर्मिता |
| 8 | गुडूची कटुका तिक्ता स्वादुपाका रसायनी । संग्राहिणी कषायोष्णा लघ्वी बल्याऽअग्निदीपनी । दोषत्रयामतृड्दाहमेहकासांश्च पाण्डुताम् |
| 9 | कामलाकुष्ठवातास्रज्वरकृमिवमीन्हरेत् । प्रमेहश्वासकासार्शःकृच्छ्रहृद्रोगवातनुत् |

### 3d. Content by category: the words as printed. Classification is for review [BAMS]
| Category | Words in the text | Verse |
|---|---|---|
| Synonyms | guḍūcī, madhuparṇī, amṛtā, amṛtavallarī, chinnā, chinnaruhā, chinnodbhavā, vatsādanī, jīvantī, tantrikā, somā, somavallī, kuṇḍalī, cakralakṣaṇikā, dhīrā, viśalyā, rasāyanī, candrahāsā, vayasthā, maṇḍalī, devanirmitā | 6–7 |
| Taste, quality, potency, post-digestive effect (rasa, guṇa, vīrya, vipāka) | kaṭukā, tiktā, kaṣāya-, uṣṇā, svādupākā, laghvī | 8 |
| Actions | rasāyanī, saṃgrāhiṇī, balyā, agnidīpanī | 8 |
| Removes (*haret*, *-nut*) | doṣatraya, āma(?), tṛṭ, dāha, meha, kāsa, pāṇḍutā, kāmalā, kuṣṭha, vātāsra, jvara, kṛmi, vamī; prameha, śvāsa, kāsa, arśaḥ, kṛcchra, hṛdroga, vāta | 8–9 |
| Commentary or references | none shown [C] | — |

---

## 4. NIIMH vs GRETIL (`data/sources/bhavaprakasa.txt`)

### 4a. Verse by verse
| Content | GRETIL 1947 | NIIMH | Match |
|---|---|---|---|
| Rāvaṇa abducts Sītā | 1 | 1 | wording matches (word spacing differs) |
| Rāma kills Rāvaṇa | 2 | 2 | **wording differs:** *hṛto* vs *vṛto* |
| Indra pleased | 3 | 3 | matches (spacing) |
| Indra revives the monkeys | 4 | 4 | matches (spacing) |
| Amṛta drops become Guḍūcī | 5 | 5 | matches (spacing) |
| Synonyms, part 1 | 6 | 6 | matches. NIIMH adds the label *guḍūcī nāmāni-* |
| Synonyms, part 2 | 7 | 7 (first two half-lines) | matches |
| Synonyms, end (*candrahāsā … devanirmitā*) | 8, first half | 7, third half-line | **numbering differs;** spelling *vayaḥsthā* vs *vayasthā* |
| Properties (*guḍūcī kaṭukā … rasāyanī*) | 8, second half | 8 | matches |
| *saṃgrāhiṇī … pāṇḍutām* | 9 | 8 | **wording differs:** *-dīpinī* vs *-dīpanī* |
| *kāmalā … haret* | 10, first half | 9 | spelling: *krimi* vs *kṛmi*; spacing: *vamīn haret* vs *vamīnharet* |
| *prameha … vātanut* | 10, second half | 9 | matches |
| Next plant (tāmbūla) | 11 | 10 | numbering shifts by 1 from here on |

**Missing verses: none.** Both texts contain the same 9½ couplets of Guḍūcī material. They group the half-lines into
verses differently: GRETIL uses 2 half-lines per verse throughout; NIIMH uses 3 in verses 7 and 8 [C].

### 4b. Differences found by a word-by-word comparison [C]
| Type | GRETIL | NIIMH |
|---|---|---|
| **Wording** | *hṛto* vānarasainyena (v.2) | *vṛto* |
| **Wording** | balyā*gnidīpinī* | balyā'*agnidīpanī* |
| Spelling | *vayaḥsthā* | *vayasthā* |
| Spelling | *krimi* | *kṛmi* |
| Encoding | *laṅkeśvaro* | *laṅgkeśvaro* (converter artifact, see 3b¹) |
| Word spacing (5 places) | *balavānrāmo*, *parituṣṭaś ca*, *kecid rākṣasair nihatā*, *petus tebhyo*, *vamīn haret* | joined or split the other way |
| Avagraha | *amṛtāmṛtavallarī* | *amṛtā'amṛtavallarī* |

### 4c. What NIIMH adds
- **The rest of the Guḍūcyādivarga** (verses 10–261 and later entries) and 21 more chapters [C].
- **Entry labels with verse ranges** (`selAdhi`) and entry headings, which map each verse range to a plant [C].
- **A label for the synonym block** (*guḍūcī nāmāni-*) [C].
- Devanagari and other scripts, rendered in the browser [C].
- **No** translation, commentary or source reference for Guḍūcī [C].

---

## 5. Comparison against the BPN Guḍūcī rows in the sheet

**Scope** [C]:
- 23 rows cite BPN for Guḍūcī: properties PC-001 to PC-011, indications IN-001 to IN-012.
- All are `status = draft`, with `verse_ref = "Guḍūcyādi varga – Guḍūcī (verse no. TBD)"`.
- **The synonyms tab has no BPN Guḍūcī rows.** Its 6 BPN rows are for Yaṣṭīmadhu and Aparājitā.

**The sheet's quoted verse (`verse_dev`)** is the same Devanagari text on all 23 rows. It reads *बल्याग्निदीपनी* and
*कृमि*, **matching NIIMH, not GRETIL** (*-dīpinī*, *krimi*). It **stops at *…वमीन्हरेत्***, leaving out the last
half-line, *pramehaśvāsakāsārśaḥkṛcchrahṛdrogavātanut*. That's NIIMH verse 9b, GRETIL verse 10b [C].

| Row | Claim | Wording in NIIMH | NIIMH ref | Supported by the text? | Review needed |
|---|---|---|---|---|---|
| PC-001 | rasa: kaṭu | *kaṭukā* | 4.8 | wording present | **[BAMS]** whether *kaṭukā* here means kaṭu rasa |
| PC-002 | rasa: tikta | *tiktā* | 4.8 | yes | — |
| PC-003 | rasa: kaṣāya | *kaṣāyoṣṇā* | 4.8 | yes | — |
| PC-004 | vipāka: madhura | *svādupākā* | 4.8 | yes | — |
| PC-005 | vīrya: uṣṇa | *kaṣāyoṣṇā* | 4.8 | wording present | **[BAMS]** reading *uṣṇā* as vīrya |
| PC-006 | guṇa: laghu | *laghvī* | 4.8 | yes | — |
| PC-007 | karma: rasāyana | *rasāyanī* | 4.8 (also listed as a name in 4.7) | yes | **[BAMS]** note it also appears as a synonym |
| PC-008 | karma: saṃgrāhī | *saṃgrāhiṇī* | 4.8 | yes | — |
| PC-009 | karma: balya | *balyā* | 4.8 | yes | — |
| PC-010 | karma: agnidīpana | *agnidīpanī* (GRETIL *-dīpinī*) | 4.8 | yes | **[BAMS]** confirm the variant doesn't change the meaning |
| PC-011 | doṣa: tridoṣahara | *doṣatrayāma…* | 4.8 | wording present | **[BAMS]** how to split *doṣatraya-āma* |
| IN-001 | āma | *doṣatrayāma…* | 4.8 | depends on the split | **[BAMS]** (as PC-011) |
| IN-002 | tṛṣṇā | *-tṛḍ-* | 4.8 | yes | — |
| IN-003 | dāha | *-dāha-* | 4.8 | yes | — |
| IN-004 | prameha | *-meha-* (4.8), *prameha-* (4.9) | 4.8–9 | yes | **[BAMS]** *meha* vs *prameha*. Safety: diabetes caution (CA-003) |
| IN-005 | kāsa | *-kāsāṃś* (4.8), *-kāsa-* (4.9) | 4.8–9 | yes | — |
| IN-006 | pāṇḍu | *pāṇḍutām* | 4.8 | yes | — |
| IN-007 | kāmalā | *kāmalā-* | 4.9 | yes | — |
| IN-008 | kuṣṭha | *-kuṣṭha-* | 4.9 | yes | — |
| IN-009 | vātarakta | *-vātāsra-* | 4.9 | wording present | **[BAMS]** whether *vātāsra* = vātarakta |
| IN-010 | jvara | *-jvara-* | 4.9 | yes | — |
| IN-011 | krimi | *-kṛmi-* | 4.9 | yes | spelling only |
| IN-012 | chardi | *-vamī-* | 4.9 | wording present | **[BAMS]** whether *vamī* = chardi |

**Items in the verse with no sheet row** [C]: śvāsa, arśas, kṛcchra, hṛdroga, vāta (*-vātanut*), all in verse 4.9;
and the 21 synonyms in 4.6–7. I haven't added any rows; that's for a person to decide.

**Verdict for the rows** [C]: no row is contradicted by NIIMH, and every row's wording is in verses 8–9. The verse
numbers stay unconfirmed **for the cited edition** (Singh & Bishnoi 2021): NIIMH's "4.8" or "4.9" is an e-Nighantu
reference, not that edition's.

---

## 6. Edition and provenance

| Question | Finding |
|---|---|
| Base edition stated? | **No.** The book's `?mod=about` page shows only the title (*śrībhāvamiśraviracita bhāvaprakāśanighaṇṭu [bhāvaprakāśa-pūrvakhaṇḍa-prathamabhāga-miśraprakaraṇa]*). The site Preface and Foreword name no edition for any nighaṇṭu [C] |
| Editor, publisher, year, volume | Not stated [C]. The Preface thanks three vaidyas "for providing the copies of some Nighantu which were referred for comparison" but doesn't say which [D] |
| Site date | Preface by A. Narayana (Director, NIIMH), 22-03-2012. Foreword by R. B. Devalla (DG, CCRAS), 26-03-2012 [D] |
| Same as Singh & Bishnoi 2021? | **No, not the 2021 printing.** The site predates it by 9 years [D]. Numbering also differs: Yaṣṭīmadhu is 2.128–129 on NIIMH but 143–145 in the sheet [C]. Whether it follows an *earlier* edition by the same editors is **unknown** [A] |
| What it is | **A transcription of an unidentified printed edition, by a government body (CCRAS/NIIMH)** [C/A] |

---

## 7. Copyright and licensing

**What is confirmed**
- Every page shows: "Copyright © Central Council for Research in Ayurvedic Sciences (CCRAS), New Delhi - All
  Rights Reserved" and "e-Nighantu Designed and Developed by National Institute of Indian Medical Heritage (NIIMH),
  Hyderabad" [C].
- The disclaimer says the Department of AYUSH "shall not be responsible for any inadvertent error(s)" [D].
- No terms-of-use page, licence or permission statement was found [C].
- `robots.txt` allows all crawlers [C]. That's a crawling instruction, **not a copyright licence**.

| Question | Assessment |
|---|---|
| Academic research and local analysis | The site doesn't address it. Reading is public. India's fair-dealing exception for private use including research (Copyright Act 1957, s.52(1)(a)) is commonly relied on [A]; check with the institution |
| Store HTML locally | Not addressed [C]. Keep any copy local, git-ignored and unshared, as the project already plans (D15, `pramana/enighantu.py` docstring) [D]. This is a project policy, not a granted right |
| Quote short passages in an academic report | Likely acceptable as fair dealing for criticism or review, with citation [A] |
| Show verses publicly on the Hugging Face Space | **Not permitted by anything on the site.** "All Rights Reserved" plus a public deployment means **written permission from CCRAS is needed** first |
| Redistribution | Not permitted without permission [C: All Rights Reserved] |
| Automated extraction | Not addressed. robots.txt allows crawling [C]. Asking CCRAS/NIIMH is advisable before any bulk fetch [A] |

The Sanskrit work itself is centuries old. What may be protected is CCRAS's digital edition (its selection,
corrections and encoding) [A]. The team shouldn't separate the two without advice.

---

## 8. Technical feasibility of integration

| Item | Finding |
|---|---|
| Can the current downloader support BPN? | **Yes, with one `BOOKS` entry** [C]: the path is `bhavaprakashanighantu/`. `fetch()` runs through `selSthana` (1 option) and `selAdhyaya` (24 options): 24 POSTs of about 0.6–0.7 MB each, so roughly 15 MB in total [A, from the size of chapter 4] |
| Has the site changed since the code was written (28 Nov)? | **No change found.** Same form fields, `sloka_trans_N` divs, `||N||` verse ends, and IAST via `scriptName` [C] |
| Stability | Two repeat fetches gave identical 261-verse results, about 1 s each. No cookies or sessions, no anti-bot challenge, no rate-limit headers [C]. Behaviour under bulk load wasn't tested. Keep the existing 1 s pause |
| What a Guḍūcyādi-only fetch would need | `python -m pramana.enighantu fetch --book BPN` fetches all chapters. `fetch()` filters by `sthanas` only, and there's one section, so fetching **only chapter 4** would need a chapter filter. That's a code change [C] |

**Issues to fix before relying on parsed BPN text** [C]:
1. **`to_iast` turns `~g`/`~j` into `ṅg`/`ñj`** (e.g. *laṅgkeśvaro*, *bṛhatpañjcamūla*). The site's `~g` and `~j`
   mean *ṅ* and *ñ*.
2. **The avagraha after *ā* comes out as `ā'a`** (*amṛtā'amṛta-*).
3. **Editorial labels get mixed into verse text** (*guḍūcī nāmāni-*).
4. **Plant entries aren't captured.** `parse_page` ignores `adhikranaTitle` headings and the `selAdhi` verse ranges,
   which would map verses to plants.
5. **Trailing text gets an "(end)" reference.**

**Source id: a team decision.** Labelling e-Nighantu text `BPN` would mix it with rows citing Singh & Bishnoi 2021.
A separate id (e.g. `BPN-eN`) would keep editions apart. Changing `BOOKS` or the sheet's sources tab is a code or
sheet change, and wasn't done.

`pipeline/paryaya/sources.py` (GRETIL and SARIT only) isn't involved. `docs/resources.md` already describes
e-Nighantu and its "All Rights Reserved" status [D].

---

## 9. Unverified claims and questions for the clinical lead (Dr. Bindhya Saju)

1. **PC-001:** does *kaṭukā* in 4.8 mean kaṭu rasa here?
2. **PC-005:** should *uṣṇā* (in *kaṣāyoṣṇā*) be recorded as uṣṇa vīrya?
3. **PC-011 / IN-001:** is *doṣatrayāma-* to be split *doṣatraya + āma* (giving both tridoṣahara and āma)?
4. **IN-009:** is *vātāsra* recorded as vātarakta?
5. **IN-012:** is *vamī* recorded as chardi?
6. **IN-004:** *meha* (4.8) and *prameha* (4.9). One indication or two? This also bears on the diabetes caution
   (CA-003).
7. **PC-007:** *rasāyanī* appears both as a synonym (4.7) and as an action (4.8). Confirm it's an action in 4.8.
8. **Variant readings:** *agnidīpanī* vs *-dīpinī*; *vṛto* vs *hṛto*; *vayasthā* vs *vayaḥsthā*. Which reading
   should Pramāṇa show?
9. **Missing items:** should rows be added for śvāsa, arśas, kṛcchra, hṛdroga, vāta (4.9) and the 21 synonyms
   (4.6–7)?
10. **Cited edition:** does Singh & Bishnoi 2021 number these verses, and how? This stays open until a copy is
    checked.

---

## 10. Recommended next steps

1. **Clinical lead** reviews §9 and §5. Any changes go into the Google Sheet (people only).
2. **Get a copy of Singh & Bishnoi 2021** to fill in `verse_ref` for the cited edition (see
   `docs/bhavaprakasa_acquisition_review.md`). Until then, keep "verse no. TBD", or record the e-Nighantu reference
   in a note column labelled as such.
3. **Team decision:** either keep BPN = Singh & Bishnoi, or add a separate source (e.g. `BPN-eN`) for e-Nighantu.
4. **Write to CCRAS/NIIMH** asking permission for (a) local automated extraction and (b) showing short verse
   passages on the public Space.
5. **If local integration is approved (E1):** add the `BPN` path to `BOOKS`, fix the 5 converter and parser issues
   in §8, add a chapter filter, keep the 1 s pause, store only in `data/sources/enighantu/` (git-ignored), and add
   tests.
6. Until permission arrives, the public app shows the **citation** (book, chapter, verse), not the e-Nighantu
   verse text.

---

## Verdicts

| Verdict | Answer | Evidence and uncertainty |
|---|---|---|
| **Suitable for research and verification** | **Yes**, with care | Complete, consistent and reproducible; issued by a government body; matches GRETIL closely and contains the wording of all 23 sheet rows. Uncertainties: base edition unknown; a few variant readings; transliteration artifacts in our converter |
| **Suitable for local integration, subject to conditions** | **Yes, conditionally** | Technically simple (one `BOOKS` entry), and the site hasn't changed. Conditions: local and git-ignored only, cited, rate-limited, converter fixed, a separate source id from Singh & Bishnoi, and ideally permission from CCRAS/NIIMH for automated extraction. Legal basis for local storage is assumed fair dealing, not a granted right |
| **Suitable for public verse display** | **No** (not without permission) | "All Rights Reserved" on every page; no licence or terms grant. Public accessibility and robots.txt are not permission. Citations without verse text are fine |
| **Same edition as Singh & Bishnoi 2021** | **No** for the 2021 printing; otherwise **unknown** | The site is from 2012, and Yaṣṭīmadhu numbering differs (128–129 vs 143–145). The underlying edition isn't stated anywhere |
