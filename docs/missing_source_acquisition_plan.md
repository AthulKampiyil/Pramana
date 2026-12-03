# Missing Source Acquisition Plan

_Prepared 1 Dec 2026, following the Source Completeness and Provenance Audit (30 Nov 2026). Read-only: nothing was
downloaded or installed, and no code or Excel file was changed._

**Evidence labels**
- **[C] Confirmed:** checked in the downloaded files or in `data/medhya_kb.xlsx`.
- **[D] Documented:** stated in this repo's docs (`docs/resources.md`, `HANDOFF.md`, `PLAN.md`, `pipeline/paryaya/sources.py`,
  `pramana/enighantu.py`). Not re-checked online for this plan.
- **[A] Assumption:** needs checking before anyone relies on it.

No URL, edition or licence below is new: each one comes from those files. Where the repo doesn't give an edition or
licence, this plan says **"not recorded"**.

---

## 1. What is in the corpus now

`data/sources/` holds the 11 files configured in `pipeline/paryaya/sources.py` (`FILES`) [C]. There is **no**
`data/sources/enighantu/` folder (e-Nighantu has never been fetched on this machine) and **no** `private/` folder
(VARI's compilation) [C].

Sources tab of `data/medhya_kb.xlsx` against the corpus. "Rows" means rows in the claim tabs that cite the source [C]:

| Sheet `source_id` | Name | Edition in sheet | Rows | In corpus? |
|---|---|---|---:|---|
| BPN | Bhāvaprakāśa Nighaṇṭu | Singh & Bishnoi transl., Chaukhamba 2021 | 67 | **Partial**: GRETIL 1947 ed., 3 chapters (different edition) |
| NR | Nighaṇṭu Ratnākara | not recorded | 23 | **Missing** |
| RN | Rāja Nighaṇṭu | not recorded | 19 | Present: GRETIL, Calcutta 1933 |
| DhN | Dhanvantari Nighaṇṭu | not recorded | 18 | **Missing** |
| MPN | Madanapāla Nighaṇṭu | not recorded | 12 | **Missing** |
| CS | Caraka Saṃhitā | Acharya JT (ed.), Chaukhambha 2015 | 10 | Present: SARIT root text (Trikamji ed.) and GRETIL parts |
| SNB | Śāligrāma Nighaṇṭu Bhūṣaṇa | not recorded | 9 | **Missing** |
| AH | Aṣṭāṅga Hṛdaya | Paradkar HS (ed.), Chaukhambha 2015 | 4 | Present: SARIT (Das & Emmerick, a different edition) |
| KN | Kaiyadeva Nighaṇṭu | not recorded | 0 (planned for the demo leaf verse, PLAN §4) | **Missing** |
| CS-AD | Āyurvedadīpikā of Cakrapāṇi | not recorded | 0 | **Partial**: GRETIL has the commentary only for selected Caraka chapters |
| AH-SAS | Sarvāṅgasundarā of Aruṇadatta | not recorded | 0 | **Missing** |
| ShS | Śārṅgadhara Saṃhitā | "kalpanā definitions (Madhyama khaṇḍa)" | 0 | **Missing** |
| SS | Suśruta Saṃhitā | not recorded | 0 | Present: SARIT root text |
| AN | Aṣṭāṅganighaṇṭu | ed. P.V. Sharma 1973; GRETIL e-text | 0 | Present (same edition) |
| AK | Amarakośa | "UoH Amarakosha tool" | 0 | Present: GRETIL (a different digital source from the one the sheet names) |

PLAN.md §4 also plans new sheet sources that aren't in the sources tab yet: Sōḍhala (SoN), Rājavallabha (RV),
Guṇapāṭham (GuPa), Madanādi [D]. They are listed in §6.

---

## 2. Genuinely missing vs present but incomplete

### 2a. Genuinely missing (no copy in `data/sources/`)
| Source | Rows waiting | Priority |
|---|---:|---|
| Nighaṇṭu Ratnākara (NR) | 23 | P2 |
| Dhanvantari Nighaṇṭu (DhN) | 18 | P3 |
| Madanapāla Nighaṇṭu (MPN) | 12 | P4 |
| Kaiyadeva Nighaṇṭu (KN) | 0 now; demo leaf verse planned | P5 |
| Śāligrāma Nighaṇṭu Bhūṣaṇa (SNB) | 9 | P6 |
| Aruṇadatta, Sarvāṅgasundarā (AH-SAS) | 0 | P8 |
| Śārṅgadhara Saṃhitā (ShS) | 0 | low |

### 2b. Present but incomplete, or a different edition from the one cited
| Source | What we have | Gap |
|---|---|---|
| **Bhāvaprakāśa Nighaṇṭu (BPN)** | GRETIL, 1947 Benares ed.: Harītakyādi 1–263, Karpūrādi 1–131, Guḍūcyādi 1–54 [C] | All other chapters. The rest of Guḍūcyādi. Not the cited edition, and its numbering differs: the Yaṣṭīmadhu rows cite H. 143–145, but GRETIL has the passage at 145–146 [C] |
| **Cakrapāṇi, Āyurvedadīpikā (CS-AD)** | GRETIL `caraka.txt`: commentary only for Sū 1, 12, 26–28; Ni 7; Vi 1; Śā 1; Ci 1, 2, 22 (some only in part) [C] | The commentary on every other chapter |
| Aṣṭāṅga Hṛdaya (AH) | SARIT root text, Das & Emmerick [C] | Not the cited Paradkar edition. Ut 39.44–45 numbering matches [C]; nothing else checked |
| Caraka (CS) | SARIT root text, Trikamji (1941/1981) [C] | The cited edition is a 2015 Chaukhambha printing by the same editor. Ci 1.3.30–31 matches [C] |
| Rāja Nighaṇṭu (RN) | GRETIL, Calcutta 1933 [C] | No edition recorded in the sheet. Guḍūcī is at `rajni_3.13–3.18` [C] |
| Amarakośa (AK) | GRETIL (no printed edition stated) [C] | The sheet names the UoH tool, which may number entries differently [A] |

---

## 3. Acquisition details, by priority

**Filenames.** The project defines exact filenames in only two places:
- `pipeline/paryaya/sources.py` → `FILES`: 11 fixed names.
- `pramana/enighantu.py`: e-Nighantu pages are saved as `data/sources/enighantu/<source_id>_<sthāna>_<adhyāya>.html`.
  `BOOKS` currently defines **only `MN` (Madanādi)**. The code itself says the other books' site paths are still
  to be added ("E1: add the other books' paths …").

So for every e-Nighantu book other than MN, the filename pattern is known but the site path is not. Adding it would
change `BOOKS` in `pramana/enighantu.py`, which this plan doesn't do.

### P1. Bhāvaprakāśa Nighaṇṭu, complete (BPN)
| | |
|---|---|
| Expected filename | `data/sources/bhavaprakasa.txt` holds the partial GRETIL copy [C]. Through e-Nighantu: `data/sources/enighantu/BPN_<sthāna>_<adhyāya>.html` (pattern only; no `BPN` entry in `BOOKS`) [C] |
| Edition cited in the sheet | Singh & Bishnoi (transl.), Chaukhamba, 2021 [C]. The repo records no further details (place, ISBN, volume). |
| Legitimate sources | (a) **Printed book**: the English Singh & Bishnoi edition is "only in print" [D, resources.md].<br>(b) **e-Nighantu**, https://niimh.nic.in/ebooks/e-Nighantu/: complete text, "23 vargas incl. Guḍūcyādi, Harītakyādi" [D]. Its base edition is not recorded.<br>(c) archive.org Hindi commentary editions, e.g. an item beginning `axhe-bhavaprakasha-nighantu-lalitarthakari…` [D]. The identifier is cut short in resources.md, so there is no full URL here. |
| Digital copy | Singh & Bishnoi: **none known**. e-Nighantu: searchable text on the web, fetched chapter by chapter. archive.org: page scans. |
| Licence | Singh & Bishnoi: a 2021 commercial publication, so in copyright [A]. e-Nighantu: "Copyright CCRAS, All Rights Reserved" [D]. archive.org items: not recorded; check each item. |
| Use | **Physical book needed** for the cited edition (or change the cited edition, which is a team decision). e-Nighantu: **research only**: keep it local, cite it, don't republish its text [D]. Neither is cleared for public display of verse text. |
| Resolves | The numbering of 67 BPN rows, including the Yaṣṭīmadhu offset and 23 Guḍūcī rows marked "verse no. TBD". The rasāyana yoga in HANDOFF §5 (not in the GRETIL copy) [C]. |

### P2. Nighaṇṭu Ratnākara (NR)
| | |
|---|---|
| Expected filename | none defined |
| Edition | Not recorded in the sheet. resources.md mentions "Venkateshwar Press / Khemraj editions with Hindi ṭīkā" [D]. PLAN.md says the current NR rows come from "the VARI compilation / proposal reference 4" [D]. |
| Legitimate sources | archive.org scans, e.g. an item beginning `bruhatnighanturatnakaravolume1…` [D]. The identifier is cut short, so there is no full URL here. **Not in e-Nighantu** [D]. |
| Digital copy | Scans only. No searchable text known. "Read by hand" [D, HANDOFF]. |
| Licence | not recorded |
| Use | **Manual acquisition**: someone reads the scan or a printed copy and types the verses into the Google Sheet. Research use until the licence of the chosen copy is checked. |
| Resolves | 23 property rows (Guḍūcī and Guḍūcī leaf), plus the āmavāta line mentioned in HANDOFF. |

### P3. Dhanvantari Nighaṇṭu (DhN)
| | |
|---|---|
| Expected filename | `data/sources/enighantu/DhN_<sthāna>_<adhyāya>.html` (pattern only; no `DhN` entry in `BOOKS`) |
| Edition | not recorded (sheet or repo) |
| Legitimate source | e-Nighantu, https://niimh.nic.in/ebooks/e-Nighantu/ ("Guḍūcyādi varga first") [D] |
| Digital copy | Searchable web text [D] |
| Licence | "Copyright CCRAS, All Rights Reserved" [D] |
| Use | **Research only.** Keep the HTML local and cite the book and chapter. Don't redistribute it or show long passages publicly without permission. |
| Resolves | 18 rows (9 properties, 9 indications), all marked "verse no. TBD" |

### P4. Madanapāla Nighaṇṭu (MPN)
| | |
|---|---|
| Expected filename | `data/sources/enighantu/MPN_<sthāna>_<adhyāya>.html` (pattern only) |
| Edition | not recorded |
| Legitimate source | e-Nighantu (PLAN: abhayādivarga first) [D] |
| Digital copy | Searchable web text [D] |
| Licence | "Copyright CCRAS, All Rights Reserved" [D] |
| Use | Research only (as P3) |
| Resolves | 12 rows (1 synonym, 6 properties, 5 indications) |

### P5. Kaiyadeva Nighaṇṭu (KN)
| | |
|---|---|
| Expected filename | `data/sources/enighantu/KN_<sthāna>_<adhyāya>.html` (pattern only) |
| Edition | not recorded |
| Legitimate source | e-Nighantu, oṣadhivarga. resources.md records a test fetch: "full Guḍūcī passage with verse numbers (7–11)" [D] |
| Digital copy | Searchable web text [D] |
| Licence | "Copyright CCRAS, All Rights Reserved" [D] |
| Use | Research only (as P3) |
| Resolves | The planned demo answer about the Guḍūcī leaf (*amṛtāśāka*; HANDOFF §5, PLAN §4). No sheet rows yet. |

### P6. Śāligrāma Nighaṇṭu Bhūṣaṇa (SNB)
| | |
|---|---|
| Expected filename | none defined |
| Edition | Not recorded in the sheet. resources.md: "DLI 1923 ed." [D] |
| Legitimate source | archive.org: https://archive.org/details/in.ernet.dli.2015.552401 [D]. **Not in e-Nighantu** [D]. |
| Digital copy | Scan only; "read by hand" [D] |
| Licence | not recorded. A 1923 printing may be out of copyright in some countries [A]; check the archive.org item's rights statement. |
| Use | **Manual acquisition** (read the scan). Public use depends on the rights check. |
| Resolves | 9 rows (1 synonym, 7 properties, 1 indication) |

### P7. Cakrapāṇi, Āyurvedadīpikā, complete (CS-AD)
| | |
|---|---|
| Expected filename | None in `sources.py`. resources.md names the SARIT file `cakrapanidatta-ayurvedadipika.xml` (7 MB), "available, not yet downloaded" [D]. |
| Edition | Not recorded in the sheet. The partial GRETIL copy uses Trikamji (ed.), Chaukhambha Sanskrit Sansthan, 1994 (Kashi Sanskrit Series 228) [C]. The SARIT file's base edition hasn't been checked. |
| Legitimate sources | SARIT, https://sarit.indology.info [D]. The download link would presumably follow the pattern `sources.py` uses (`https://raw.githubusercontent.com/sarit/SARIT-corpus/master/` + filename) [A, unchecked]. Also e-Samhita Caraka: https://niimh.nic.in/ebooks/ecaraka/ [D]. |
| Digital copy | Yes: SARIT TEI XML; e-Samhita web pages [D] |
| Licence | The three SARIT files we have are CC BY-SA 3.0 [C]. **This file's licence hasn't been checked**: read its TEI header after download. e-Samhita's terms are not recorded. |
| Use | If CC BY-SA is confirmed, suitable for public deployment with attribution. Adding it to the project changes `FILES` in `sources.py` (a code change; not done here). |
| Resolves | Commentary support for CS claims beyond the GRETIL parts. No sheet rows cite CS-AD yet. |

### P8. Aruṇadatta, Sarvāṅgasundarā on Aṣṭāṅga Hṛdaya (AH-SAS)
| | |
|---|---|
| Expected filename | none defined |
| Edition | Not recorded in the sheet. resources.md: an archive.org scan of the "1939 Nirṇaya Sāgara ed." (with Hemādri) [D] |
| Legitimate sources | wisdomlib (read online): https://www.wisdomlib.org/hinduism/book/ashtanga-hridaya-samhita-sanskrit [D]. Scan: https://archive.org/details/ashtangahrdaya [D] |
| Digital copy | wisdomlib: web text. archive.org: scan with OCR [D] |
| Licence | not recorded for either. wisdomlib's terms need checking before any reuse [A]. |
| Use | **Manual or research use** until terms are checked. No downloader exists. |
| Resolves | Commentary support for AH claims (e.g. Ut 39). No sheet rows cite AH-SAS yet. |

### Lower priority
| Source | Repo information | Notes |
|---|---|---|
| Śārṅgadhara Saṃhitā (ShS) | archive.org: https://archive.org/details/SarngadharaSamhita (1945 ed.) and a 1927 English manual (`koviloor-book-KVC0562`); "scan only, read by hand" [D] | Used for kalpanā definitions; no claim rows. Licence not recorded. |
| Sōḍhala, Rājavallabha, Madanādi | e-Nighantu [D]. Rājavallabha also on archive.org (Śāligrāma Hindi ṭīkā) [D] | Planned sheet sources (PLAN §4). MN is the only book already in `BOOKS` [C]. |
| Guṇapāṭham (Malayalam) | "not found online"; only VARI or a library [D] | **Physical book / manual acquisition** |
| Ayurvedic Pharmacopoeia of India, Part I Vol. I | archive.org Wellcome scans `b32220522_0002 … _0009` (1989 eds.) and `AyurvedicPharmacopoeiaOfIndiaAllVolume` [D] | Botanical identity and part used. Important for safety wording. |

---

## 4. WHO PDF: can it be extracted with what is already installed?

**Short answer: not reliably, without installing something.** [C]

- **No PDF tool is installed.** `pdftotext`, `mutool`, `qpdf` and Ghostscript are not on PATH. No PDF program was
  found in Program Files.
- **No PDF library is installed in `.venv`.** None of pypdf, PyPDF2, PyMuPDF or pdfplumber is installed. The full
  `pip list` was checked.
- **Python's standard library alone gets partway** (checked with a throwaway script outside the repo):
  - The PDF has 745 compressed streams and no object streams, so `zlib` can open the page contents.
  - English text in the TrueType fonts comes out readable. For example, the licence line: "…available under the Creative
    Commons Attribution-NonCommercial-ShareAlike 3.0 IGO (CC BY-NC-SA 3.0 IGO)…", and the ISBN "978-92-4-006493-5
    (electronic version)".
  - The IAST and Devanagari columns most likely use the 4 Type0/Identity-H fonts. Those need each font's character map
    to decode, so a simple script would garble the diacritics [A, likely]. That would mean writing a new parser, not
    using an existing tool.
- **Manual option:** Microsoft Edge, which comes with Windows 11, can display the PDF so text can be copied by hand.
  That isn't a reproducible pipeline.

**Recommended (needs approval, because it installs software):** `pdftotext -layout`, which resources.md reports
"extracts cleanly" [D]. Installing Poppler outside the project, or pypdf in a separate throwaway environment, changes
no project dependency. Write the output only to the git-ignored `data/sources/who/` folder.

Licence confirmed from inside the PDF: **CC BY-NC-SA 3.0 IGO** [C]. The page tree says 608 pages, but resources.md
says 439 pages. That still needs settling.

---

## 5. Licence summary for deployment

| Licence or status | Sources | Research | Public HF Space |
|---|---|---|---|
| CC BY-SA 3.0 [C] | SARIT Caraka, Suśruta, Aṣṭāṅga Hṛdaya | yes | yes, with attribution and share-alike |
| CC BY-SA 4.0 [D] | Monier-Williams (Cologne) | yes | yes, with attribution |
| CC BY-NC-SA 4.0 [C] | GRETIL: BPN (partial), RN, AN, AK, Caraka parts | yes | non-commercial academic use only |
| + "personal studies and research only" [C] | GRETIL Amarakośa (original header) | yes | doubtful: ask before displaying publicly |
| CC BY-NC-SA 3.0 IGO [C] | WHO IST Ayurveda | yes | non-commercial, with attribution |
| "All Rights Reserved" (CCRAS) [D] | e-Nighantu: BPN complete, DhN, MPN, KN, Sōḍhala, Rājavallabha, Madanādi | yes: keep local, cite | **no republishing** without permission |
| Not stated [D] | NAMASTE SAT | treat as research only | not until terms are confirmed |
| Not recorded | archive.org scans (NR, SNB, ShS, AH 1939), wisdomlib | check each item | not until checked |
| In copyright [A] | Singh & Bishnoi 2021 (print) | short quotations for checking | no |

Public access to a site is not permission to reuse its text.

---

## 6. Suggested order of work

| # | Action | Type | Needs |
|---|---|---|---|
| 1 | Obtain the Singh & Bishnoi 2021 BPN (library or purchase), **or** the team decides to cite a different BPN edition | **Physical book** / decision | Team leader, BAMS lead |
| 2 | Add e-Nighantu book paths for BPN, DhN, MPN, KN (then Sōḍhala, Rājavallabha) to `BOOKS` and run `python -m pramana.enighantu fetch` | Code change + download (research only) | E1, approval |
| 3 | Read Nighaṇṭu Ratnākara from an archive.org scan or print copy; enter the verses in the Google Sheet | **Manual** | BAMS lead |
| 4 | Read Śāligrāma Nighaṇṭu Bhūṣaṇa from https://archive.org/details/in.ernet.dli.2015.552401 | **Manual** | BAMS lead |
| 5 | Add SARIT `cakrapanidatta-ayurvedadipika.xml` to `sources.py` after checking its licence header | Code change + download | E1, approval |
| 6 | Decide how to access Aruṇadatta (wisdomlib vs 1939 scan) after checking terms | **Manual** / decision | BAMS lead |
| 7 | Extract the WHO PDF text with `pdftotext -layout` (or pypdf in a separate environment) | Install a tool (approval) | anyone |
| 8 | Record editions for RN, SS, DhN, MPN, KN, NR, SNB in the Google Sheet sources tab | Sheet edit (person only) | E1 / BAMS lead |
| 9 | Confirm licences for NAMASTE, archive.org items, wisdomlib before showing their text on the public Space | Check | team leader |
| 10 | Obtain Guṇapāṭham pages and the Ayurvedic Pharmacopoeia Guḍūcī monograph | **Physical book** / manual | VARI, library |
