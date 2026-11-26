# Student A – Synonyms (paryāya) with the Paryāya Finder

**Owner:** Student A · **When:** 23 Nov – 6 Dec 2026 (first version), then ongoing
**Tool:** `pipeline/paryaya/` (built for this project) · **Output:** `data/synonym_candidates.xlsx`
**No Sanskrit expertise needed:** the tool reads the texts; you run it, do mechanical checks, and prepare
a short list for the experts. Experts make the language decisions.

---

## 1. Why synonyms matter

Classical texts use many names for one herb (Guḍūcī = Amṛtā = Chinnaruhā = Vatsādanī …). Without the full
list, Student B misses every verse that uses another name. Some names are also **shared by several plants**,
and the knowledge base must record that.

---

## 2. What the tool does

```
open Sanskrit e-texts (GRETIL)              Monier-Williams dictionary (Cologne)
  Rājanighaṇṭu, Aṣṭāṅganighaṇṭu,                    │  word list + plant identifications
  Amarakośa, Bhāvaprakāśa (part)                    │
            │                                       ▼
            ├─► 1. find every verse with a known name of the herb
            ├─► 2. grow it into the full synonym ENTRY (until "… N names" or the property verse)
            ├─► 3. is it the herb's OWN entry?  (main name first + the next property verse names the herb)
            │        otherwise: our herb's name is used for ANOTHER plant → recorded as evidence
            ├─► 4. split the entry into names (repair sandhi, split names run together)
            ├─► 5. evidence per name: count check · Monier-Williams · other texts · shared / homonym
            └─► 6. confidence high / medium / low + suggested status  →  data/synonym_candidates.xlsx
```

**The built-in check:** Nighaṇṭus often state how many names they give. *"ity eṣā śaṅkhapuṣpī syād uktā
dvādaśanāmabhiḥ"* means "thus Śaṅkhapuṣpī, told by **12** names". The tool compares that number with
what it extracted (`count_check`).

---

## 3. Run it

```bash
source .venv/bin/activate
python -m pipeline.paryaya.sources            # first time only: downloads the texts (~55 MB) to data/sources/
python -m pipeline.paryaya.find_synonyms      # the 4 core herbs  → data/synonym_candidates.xlsx
python -m pipeline.paryaya.find_synonyms --all            # + Brāhmī, Vacā
python -m pipeline.paryaya.find_synonyms --herb guduci    # one herb
```

The first run builds a Monier-Williams index (about 1 minute). After that a run takes about 15 seconds.

---

## 4. Results of the first run (16 Nov 2026)

| Herb | Own entry found | Names | Count check | Notes |
|---|---|---|---|---|
| Guḍūcī | RN 3.13–3.16; AK 2.4.261 | 36 | **31 / 31 OK** | 7 names of the *kanda* variety flagged; 2 regional names ("the eastern one is called …") |
| Śaṅkhapuṣpī | RN 3.131–3.132 | 12 | **12 / 12 OK** | |
| Yaṣṭīmadhu | RN 5.144; AN 29; BPN 145; AK 2.4.315 | 20 | **8 / 8 OK** (RN) | *klītanaka*, *madhūlikā* flagged as varieties |
| Maṇḍūkaparṇī | **none** in RN/AN/BPN | 9 (AK only) | – | The name appears inside the entries of **Brāhmī, Mañjiṣṭhā, Ādityabhaktā, Śyonāka**: an identity question for VARI |
| Brāhmī (optional) | RN 4.63–4.65 | 24 | | Contains *maṇḍūkī*, *matsyākṣī*: the Brāhmī/Maṇḍūkaparṇī overlap is in the text itself |
| Vacā (optional) | none found yet | 0 | | Needs extra seed names (not tuned yet) |

---

## 5. How to read `data/synonym_candidates.xlsx`

| Sheet | What it shows |
|---|---|
| `summary` | Per herb: own entries found, and which other plants share its name |
| `candidates` | One row per name: `confidence`, `suggested_status`, where it was found, Monier-Williams check, flags, the verse text |
| `entries` | Every entry found. `OWN ENTRY` = the herb's synonym entry. Other rows = our herb's name used for another plant |
| `paste_into_synonyms_tab` | Ready to paste into the `synonyms` tab of the Google Sheet (same columns) |

**Confidence**
- **high:** in the herb's own entry, and confirmed by a second text, the count check, or Monier-Williams
- **medium:** in one entry only
- **low:** word not recognised (spelling/sandhi), or only in a neighbouring Amarakośa half-verse

**Suggested status `uncertain`** is set when the name is shared with other plants, is a homonym, is a variety, or has low confidence.

**Flags explained**

| Flag | Meaning | Who decides |
|---|---|---|
| also listed in entries of other plants | Same name used for another plant | Expert (keep, with `shared_with`) |
| RN lists it as a word with several meanings | Rājanighaṇṭu's homonym chapters list it | Expert |
| listed after anyā / pūrvā / uttarā | Probably a **variety**, not a plain synonym | Expert |
| written as "called …" | Regional / descriptive name | Expert |
| split from a run-together word | The tool separated two joined names | You: does each part appear in another source? Otherwise expert |
| not in Monier-Williams | Spelling or sandhi uncertain | Expert (low priority) |
| Amarakośa only / next half-verse | Amarakośa doesn't mark where a set ends | Expert |

---

## 6. Your workflow (no Sanskrit needed)

1. **Run the tool** (section 3).
2. **Mechanical checks:** for each `high` row, confirm the name appears in the `evidence_verses` text. Use Ctrl+F; the tool shows the verse. Note any mismatch in `expert_comment`.
3. **Paste:** copy the rows of `paste_into_synonyms_tab` into the `synonyms` tab of the Google Sheet
   (`entered_by = A`, `check_note` already says "auto (confidence); flags").
4. **Check the sheet:** download it and run `python pipeline/build_kb.py --check`. It must show no errors.
5. **Build the expert list** (one or two pages, for VARI meeting 1):
   - the `summary` row for **Maṇḍūkaparṇī** (identity question) and **Brāhmī**
   - all `uncertain` rows, grouped by flag (varieties, shared names, regional names)
   - a random sample of ~10 `high` rows for spot-checking
6. **After the meeting:** fill `vari_decision` in the Google Sheet; set `status` to accepted / rejected / edited.
7. **Re-run when needed:** if VARI confirms extra main names (e.g. Maṇḍūkaparṇī = *maṇḍūkī* in some text),
   add them to `SEEDS` / `PRIMARY` at the top of `pipeline/paryaya/find_synonyms.py` and run again.

### Task A2: condition names (`data/legacy/condition_map.csv`)
This is still lookup work, but it needs no Sanskrit knowledge. For each condition name, look up its root word
(krodha, smṛti, buddhi …) in the [UoH Amarakosha tool](https://sanskrit.uohyd.ac.in/scl/amarakosha/frame.html),
which lists the synonyms automatically. If two condition names use synonymous root words (kopa / krodha /
roṣa), write the merge in `same_as_other_condition?` and mark it for expert confirmation. Don't merge
anything yourself without that confirmation.

---

## 7. Limits (say these openly in reports)

- **Sources:** only open e-texts are used. Bhāvaprakāśa on GRETIL is **partial**; Dhanvantari, Kaiyadeva,
  Madanapāla Nighaṇṭu are **not** available as open e-texts. Their synonyms must come from the printed
  editions or e-Nighantu (an expert or the library can help), entered as normal rows.
- **Heuristics:** sandhi repair and entry boundaries are rule-based. That's why every row goes through
  the status workflow, and nothing is marked accepted automatically.
- **Monier-Williams** plant identifications are from the 19th century and sometimes wrong (it calls
  Maṇḍūkaparṇī *Rubia munjista*). The tool uses MW only as **supporting** evidence.
- **Possible extension:** an LLM pass (e.g. Claude) for the `low` rows, to propose sandhi splits with
  explanations, still followed by expert review.

---

## 8. Done when

- [ ] Tool run for the 4 herbs; output reviewed (mechanical checks done)
- [ ] Rows pasted into the `synonyms` tab; `build_kb.py --check` shows no errors
- [ ] One-page expert list ready for VARI meeting 1 (Maṇḍūkaparṇī identity, varieties, shared names, sample)
- [ ] `condition_map.csv` lookups done; merges marked for expert confirmation
- [ ] Final list shared with Student B for the verse search

---

## Sources & licences (cite these)

- GRETIL (Göttingen Register of Electronic Texts in Indian Languages), CC BY-NC-SA 4.0: Rājanighaṇṭu (ed.
  Calcutta 1933, input O. Hellwig); Aṣṭāṅganighaṇṭu of Vāhaṭa (ed. P.V. Sharma 1973, input O. Hellwig);
  Amarakośa (input A. Sathaye); Bhāvaprakāśa, partial (ed. 1947, input O. Hellwig).
- Monier-Williams Sanskrit-English Dictionary: Cologne Digital Sanskrit Dictionaries, CC BY-SA 4.0.
