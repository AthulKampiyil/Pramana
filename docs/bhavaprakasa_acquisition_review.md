# Bhāvaprakāśa Nighaṇṭu: Priority 1 acquisition review

_1 Dec 2026. Read-only: nothing was downloaded to the project, installed, edited or committed. e-Nighantu pages were
read into memory with the project's own helpers (`pramana.enighantu._post` / `parse_page`) and **not saved**.
`data/medhya_kb.xlsx` was not changed._

**Evidence labels**
- **[C] Confirmed:** checked in a file, the sheet or the live e-Nighantu page.
- **[W] Web listing:** a bookseller or catalogue page. Not authoritative; check against the title page.
- **[A] Assumption.**

## 1. Is the Singh & Bishnoi 2021 edition available?

**It exists and is on sale** [W]. Listings agree on the editors, year and publisher, but not on the details:

| Listing | Credited as | Publisher | Year / edition | Pages | ISBN | Price, availability |
|---|---|---|---|---|---|---|
| [IBP Books](https://www.ibpbooks.in/bhavaprakasa-nighantu/p/320) | "Edited by Amritpal Singh and Dr Ashok Bishnoi"; "Sanskrit Text with English Translation", "Revised Edition" | not stated | 2021 | not stated | not stated | ₹1150, hardbound |
| [Exotic India (AZA824)](https://www.exoticindiaart.com/book/details/bhavaprakasa-nighantu-aza824/) | Amritpal Singh and Ashok Bishnoi | Chaukhambha Orientalia, Delhi | Edition 2021 | 535 | not stated | Rs.1060; stock unclear |
| [Vedrishi](https://vedrishi.com/book/bhavaprakasa-nighantu/) | Dr Amritpal Singh only | Chaukhamba Orientalia, Delhi | 2021 | 539 | "N/A" | ₹1,050, in stock |

- **Not yet established:** the ISBN, the exact page count, and whether verse numbers are printed. The sheet should
  record the editors as **Amritpal Singh & Ashok Bishnoi (eds.), Chaukhambha Orientalia, 2021, revised ed.** only
  after someone checks the title page.
- **Another listing to keep separate:** a 2007 Bhāvaprakāśa Nighaṇṭu "edited by Amritpal Singh", Chaukhambha
  Publishers, ISBN 8189469118, appeared in search results [W]. It may be an earlier edition by the same editor [A].
  Don't treat it as the same book.
- **Institutional library: not checked.** I don't know which library or catalogue login the team uses. A team
  member needs to search the college or university OPAC (and inter-library loan) for the editors' names and the year.

## 2. Does e-Nighantu have the complete text, and on which edition?

- **The text is complete** [C]. Site path: `https://niimh.nic.in/ebooks/e-Nighantu/bhavaprakashanighantu/?mod=read`.
  - One section: *bhāvaprakāśa-pūrvakhaṇḍa-miśraprakaraṇa*.
  - **24 chapters:** miśra, harītakyādi, karpūrādi, **guḍūcyādi**, puṣpa, vaṭādi, āmrādiphala, dhātu…viṣa, dhānya,
    śāka, māṃsa, kṛtānna, vāri, dugdha, dadhi, takra, navanīta, ghṛta, mūtra, taila, sandhāna, madhu, ikṣu,
    anekārthanāma.
  - The project's parser reads 261 verses in the Guḍūcyādivarga (GRETIL stops at 54) and 227 in the Harītakyādivarga
    (GRETIL numbers 263).
- **Edition: not documented.** The site's Preface (A. Narayana, NIIMH, 22-03-2012) and Foreword (R. B. Devalla,
  CCRAS, 26-03-2012) name no edition or editor for any nighaṇṭu. The Preface only thanks three vaidyas "for providing
  the copies of some Nighantu which were referred for comparison" [C, read online].
- **Licence:** "Copyright © Central Council for Research in Ayurvedic Sciences (CCRAS), New Delhi - All Rights
  Reserved". No terms-of-use page was found [C].

## 3. Guḍūcī passage, Guḍūcyādivarga 1–10: GRETIL vs e-Nighantu

The wording is almost identical, **but the verse numbering differs** [C]:

| Content | GRETIL (Benares 1947) | e-Nighantu (edition unknown) |
|---|---|---|
| Origin story | 1–5 | 1–5 |
| Synonyms (*guḍūcī madhuparṇī … devanirmitā*) | 6, 7, 8a | 6–7 (verse 7 includes *candrahāsā … devanirmitā*) |
| Properties (*guḍūcī kaṭukā tiktā … vātanut*) | 8b–10 | 8–9 |
| Next plant (tāmbūla) | 11 | 10 |

Readings that differ [C]:

| Place | GRETIL | e-Nighantu | Note |
|---|---|---|---|
| Properties, half-line 2 | *laghvī balyā**gnidīpinī*** | *laghvī balyā'**agnidīpanī*** | e-Nighantu agrees with HANDOFF.md:196 (*-dīpanī*) |
| Verse 2 | *hṛto vānarasainyena* | *vṛto vānarasainyena* | story only |
| Verse 6 | — | adds the label *guḍūcī nāmāni-* | an editorial heading, not verse text |
| Verse 7 | *vayaḥsthā* | *vayasthā* | spelling |

## 4. Can the sheet's references be reconciled?

### Guḍūcī (23 BPN rows, all "Guḍūcyādi varga – Guḍūcī (verse no. TBD)")
**Partly.** Both digital texts put the passage at the start of the Guḍūcyādivarga, but they number it differently:
GRETIL 6–10, e-Nighantu 6–9. The verse number for the cited edition (Singh & Bishnoi) **can't be filled in** without
the book.

### Yaṣṭīmadhu (25 rows citing "Harītakyādi varga 143" or "143–145")
**No.** The three numberings disagree [C]:

| | Synonyms (*yaṣṭīmadhu … madhūlikā*) | Properties (*yaṣṭī himā guruḥ …*) | The aṣṭavarga substitute verse (*rājñāmapy aṣṭavargas tu …*) |
|---|---|---|---|
| Sheet | 143 | 143–145 | — |
| GRETIL 1947 | 145 | 146 | 143 |
| e-Nighantu | 128 | 129 | 126 |

- **The sheet's 143–145 matches neither digital text.** It probably comes from Singh & Bishnoi, or from "proposal
  ref 6" [A]. Only the book can confirm it.
- **A wording difference that touches a sheet row:** GRETIL has ***vraṇa**śotha…kṣayāpahā*, but e-Nighantu has
  ***ghrāṇa**śotha…*. The sheet lists the indication **vraṇa** (draft). The BAMS lead should check which reading the
  cited edition prints.
- e-Nighantu also reads *śukalā* where GRETIL has *śukralā*. That may be a typo [A].

### Recommendations (for a person to do in the Google Sheet; not done here)
1. Keep `verse_ref` tied to **one named edition**. Don't mix numbers from GRETIL or e-Nighantu into rows that cite
   Singh & Bishnoi.
2. Until the book is checked, cite by chapter and plant name, e.g. "Harītakyādi varga – Yaṣṭīmadhu". Treat the
   current "143–145" as **unverified**.
3. Consider adding a concordance, either a note column or a proposed CSV in `data/proposed/`, listing GRETIL and
   e-Nighantu numbers next to the cited edition's.

## 5. Legitimate access options

| Option | What you get | Licence and limits | Suitable for |
|---|---|---|---|
| **Buy the Singh & Bishnoi 2021 edition** (Chaukhambha Orientalia; listings above, about ₹1,050–1,150) | The cited edition: Sanskrit with English translation | In copyright [A] | Checking and citing references. Only short quotations in the app |
| **College or university library / inter-library loan** | Same | Same | Same. Status unknown until someone searches the catalogue |
| **e-Nighantu (CCRAS/NIIMH)** | Complete Sanskrit text, 24 chapters, searchable | "All Rights Reserved"; edition undocumented | Research only: keep any copy local (`data/sources/enighantu/`, git-ignored) and cite it. Fetching it needs a `BPN` entry in `BOOKS` in `pramana/enighantu.py` (code change, not done) |
| **GRETIL** (already downloaded) | 3 chapters, 1947 Benares ed. | CC BY-NC-SA 4.0 | Non-commercial; supports the Guḍūcī passage |
| Other print editions [W] (e.g. Chunekar & Pandey; Lucas, Chaukhambha Visvabharati 2017; Vinayak A., Chaukhambha Orientalia 2021) | Different translations and numbering | In copyright [A] | Only if the team decides to change the cited edition |

## 6. Conclusion

1. **Buy or borrow the Amritpal Singh & Ashok Bishnoi (Chaukhambha Orientalia, 2021) edition.** It's for sale, and
   it's the only way to confirm the sheet's numbers. Record its ISBN and page count from the title page.
2. **Use e-Nighantu as the complete research text** for comparing readings. Don't publish its text.
3. **Leave the sheet as it is until then.** Mark the 25 Yaṣṭīmadhu references as unverified, and have the BAMS lead
   decide *vraṇa* vs *ghrāṇa* and *-dīpinī* vs *-dīpanī*.

Pages read online: e-Nighantu home, Preface (`?mod=home&con=pf`), Foreword (`?mod=home&con=fore`), and the BPN
chapters 2 and 4 (read in memory). Listings: IBP Books, Exotic India (AZA824), Vedrishi.
