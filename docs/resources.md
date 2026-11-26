# Phase 1 resources: what we have, where it is, what is still missing

_Copied from the IKS research repo on 26 Nov 2026. Card numbers (P1-C0-…) refer to that project's plan; for Pramāṇa see `PLAN.md`._

Checked on 26 Nov 2026 (card work for P1-C0-10). Every link below was opened. "In repo" means it is downloaded to
`data/sources/` by `python -m pipeline.paryaya.sources` (gitignored; never commit it).

## 1. Classical texts (Sanskrit)

| Text | Where | Machine-readable? | Status |
|---|---|---|---|
| Caraka Saṃhitā (complete root text) | [SARIT](https://sarit.indology.info) `carakasamhita.xml` | yes, verse ids | **in repo** (`caraka_sarit.xml`) |
| Cakrapāṇi, Āyurvedadīpikā (Caraka commentary) | SARIT `cakrapanidatta-ayurvedadipika.xml` (7 MB); also [e-Samhita Caraka](https://niimh.nic.in/ebooks/ecaraka/) | yes | available, not yet downloaded |
| Suśruta Saṃhitā (complete root text) | SARIT `susrutasamhita.xml` | yes | **in repo** |
| Ḍalhaṇa, Nibandhasaṅgraha (Suśruta commentary) | [e-Samhita Suśruta](https://niimh.nic.in/ebooks/esushruta/) | yes (web pages) | available, not yet fetched |
| Aṣṭāṅga Hṛdaya (complete root text) | SARIT `astangahrdayasamhita.xml` | yes | **in repo** |
| Aruṇadatta + Hemādri (AH commentaries) | [wisdomlib](https://www.wisdomlib.org/hinduism/book/ashtanga-hridaya-samhita-sanskrit) (read online); [archive.org scan, 1939 Nirṇaya Sāgara ed.](https://archive.org/details/ashtangahrdaya) | wisdomlib: yes; scan: OCR | available |
| Aṣṭāṅga Saṅgraha | SARIT `astangasangraha.xml` | yes | available |
| Śārṅgadhara Saṃhitā | archive.org scans, e.g. [1945 ed.](https://archive.org/details/SarngadharaSamhita), 1927 English manual (`koviloor-book-KVC0562`) | scan only | available, read by hand |
| Mādhava Nidāna | archive.org, e.g. [ed. with Madhukośa](https://archive.org/details/TheMadhavaNidanaOfSriMadhavakara) | scan only | available, read by hand |

## 2. Nighaṇṭus

**[e-Nighantu](https://niimh.nic.in/ebooks/e-Nighantu/)** (NIIMH / CCRAS) holds 25 lexicons as searchable text,
chapter by chapter (no login). The chapter text comes back in a Roman input scheme (`guDUcI`, `amRutA`) that can be
converted to IAST. Tested: Kaiyadeva oṣadhivarga gives the full Guḍūcī passage with verse numbers (7–11), including
*vayasaḥ sthāpanaṃ medhyam amṛtāśākam*. ⚠️ The site says "Copyright CCRAS, All Rights Reserved": use it for research,
cite it, and don't republish the text.

| Nighaṇṭu | In e-Nighantu? | Other copy |
|---|---|---|
| Bhāvaprakāśa Nighaṇṭu (**complete**, 23 vargas incl. Guḍūcyādi, Harītakyādi) | yes | GRETIL partial (in repo) |
| Dhanvantari Nighaṇṭu | yes (Guḍūcyādi varga first) | |
| Kaiyadeva Nighaṇṭu | yes | |
| Madanapāla Nighaṇṭu | yes | |
| Madanādi Nighaṇṭu (VARI's "Ma.ni.") | yes | |
| Rāja Nighaṇṭu | yes | GRETIL (in repo) |
| Aṣṭāṅga Nighaṇṭu, Amarakośa | yes | GRETIL (in repo) |
| Rājavallabha Nighaṇṭu | yes | archive.org (Śāligrāma Hindi ṭīkā) |
| Sōḍhala (Śodhala) Nighaṇṭu | yes | |
| Nighaṇṭu Ratnākara (Bṛhan) | **no** | archive.org scans: Venkateshwar Press / Khemraj editions with Hindi ṭīkā (e.g. `bruhatnighanturatnakaravolume1…`) |
| Śāligrāma Nighaṇṭu Bhūṣaṇa | **no** | archive.org: [DLI 1923 ed.](https://archive.org/details/in.ernet.dli.2015.552401) |
| Guṇapāṭham (Malayalam) | no | **not found online** |

## 3. Translations (for the team's self-check)

| Text | Where | Notes |
|---|---|---|
| Caraka (English) | [carakasamhitaonline.com](https://www.carakasamhitaonline.com/) | chapter pages with Sanskrit + English (e.g. Rasāyana Adhyāya) |
| Caraka (English, 1949 Gulabkunverba ed.) | archive.org (`umht-charaka-samhita-vol-6…` and others) | scans |
| Suśruta (English, Bhishagratna 1907–1916) | archive.org (`englishtranslati01susruoft` …) | public domain |
| Aṣṭāṅga Hṛdaya (English) | **not found openly** (Srikantha Murthy is in copyright) | need print copy — Ut 39 only |
| Bhāvaprakāśa Nighaṇṭu (English / Hindi) | archive.org: Hindi ṭīkā editions (e.g. `axhe-bhavaprakasha-nighantu-lalitarthakari…`) | English edition (Singh & Bishnoi) only in print |

## 4. Terminology (glossary, VARI point 3)

| Source | Where | What it holds | Status |
|---|---|---|---|
| WHO international standard terminologies on Ayurveda (2022) | [who.int](https://www.who.int/publications/i/item/9789240064935) | ~3,500 terms: ID (ITA-…), English term, description, IAST, Devanagari. Licence **CC BY-NC-SA 3.0 IGO** | **in repo** (`who/who_ist_ayurveda.pdf`, 439 pages; text extracts cleanly with `pdftotext -layout`) |
| NAMASTE Standardised Ayurveda Terminology (SAT-A … SAT-J) | [namaste.ayush.gov.in](https://namaste.ayush.gov.in/sat_Ayurveda) | 14,968 terms: code, Devanagari, IAST, English translation, definition | **in repo** (`namaste/ayu_sat_table_combined.xlsx`). Terms of use not stated on the page |
| CSIR–NIScPR | [niscpr.res.in](https://niscpr.res.in/) | journals (e.g. Indian Journal of Traditional Knowledge), publications | to survey in P1-C0-10 |

First test: an exact-name match finds **73 of our 102 dropdown terms** in NAMASTE SAT. Most of the rest are
inflection differences (*medhya* / *medhyam*) or compound karma words (*vātahara*), to handle in P1-C0-11 with
better matching and the WHO list.

## 5. Botanical identity, part used, dose

| Source | Where | Notes |
|---|---|---|
| Ayurvedic Pharmacopoeia of India, Part I (single-drug monographs) | archive.org: Wellcome Collection scans `b32220522_0002 … _0009` (1989 eds.) and `AyurvedicPharmacopoeiaOfIndiaAllVolume` | official botanical name, part used, dose; Guḍūcī is in Part I Vol. I |

## 6. Accounts

Nothing above needed a login. An archive.org account may be needed only for items that are "borrow only"; the
ones listed here showed as downloadable.

## 7. Still missing (only VARI or a library can give these)

1. **Guṇapāṭham** (Malayalam) pages for the herbs.
2. **Title and edition** of the book behind the Guḍūcī compilation (pp. 287–290).
3. **English translation of Aṣṭāṅga Hṛdaya Uttarasthāna 39** (Rasāyana) — a few pages from any edition.
4. **Herb–activity relationships** list (VARI point 1).
5. Their **choice of extra Medhya herbs** (VARI point 4).
6. A check of the **botanical identity** they use for Śaṅkhapuṣpī and Brāhmī.
