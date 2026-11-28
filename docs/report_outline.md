# Technical-clinical report: outline (Phase 2, 4–6 pages)

Owner: E3, clinical sections by the BAMS lead (PLAN.md §2). Every number comes from a file named below; nothing
is typed in by hand. Report every result, including where Pramāṇa is not better (HANDOFF D14).

| # | Section | Length | Content | Source in the repo |
|---|---|---|---|---|
| 1 | Problem and scope | ½ p | Guḍūcī as a Medhya Rasāyana; who it is for; why grounding matters | HANDOFF §1, §5.1 |
| 2 | System architecture | 1 p | Flow diagram (question → safety → synonyms → retrieval → AyurParam → verifier → guardrails); AyurParam's roles; the search-only embedding model; HPC + free Space split | README "How it works", PLAN §3.3, §6 |
| 3 | Knowledge sources | ½ p | Texts, editions, licences; the claim-based sheet with review status; e-Nighantu fetching | docs/resources.md, `python pipeline/build_kb.py --check` counts |
| 4 | Clinical grounding | 1 p | Key verses per demo question (only verses in the sheet, with status); cautions and their sources; what is still `draft` | sheet export, data/proposed/pramana_cautions.csv (BAMS lead) |
| 5 | Safety guardrails | ½ p | The 7 guardrails; red-team set; warning rate | pramana/safety.py, eval/questions.csv (`redteam`), summary.md `warning_rate` |
| 6 | Evaluation | 1 p | Systems A/B/C; retrieval precision@5 (BAMS judged), cited share, verified share, unsupported sentences per answer, latency CPU vs GPU | `python eval/run_eval.py` → eval/results/<run>/summary.md, retrieval.csv (judged), sentences.csv |
| 7 | Demo | ½ p | Screenshots of the 6 demo answers from the Space | app link, data/cache/demo_answers.json |
| 8 | Limitations and next steps | ½ p | Draft facts, verse numbers still TBD, thin Āmavāta evidence, CPU latency, Malayalam later | HANDOFF §11, PLAN §9 |
| 9 | Credits and licence | ¼ p | BharatGen, VARI, SARIT, GRETIL, NIIMH/CCRAS, NAMASTE, WHO; MIT | README |

## Numbers to fill (after the HPC run)
- [ ] `summary.md` for systems A, B, C on the 5 demo + 20 red-team questions (+ dev questions when written)
- [ ] precision@5 = share of `relevant = yes` in the judged `retrieval.csv`
- [ ] citation accuracy = share of `expert_supported = yes` in `sentences.csv` (system C)
- [ ] seconds per answer: GPU (HPC, from `data/cache/demo_answers.json` meta) and CPU (Space)
