# Instructions for AI agents working in this repo

Read [`HANDOFF.md`](HANDOFF.md) (context and decisions) and [`PLAN.md`](PLAN.md) (the work plan) first.

## Rules
1. **Never invent Ayurveda content.** No Sanskrit verses, verse numbers, translations, properties or doses from
   memory. Use only text from `data/` (the sheet), `data/sources/` (downloaded texts), or text a team member gives you.
2. **The Google Sheet is the source of truth for facts.** Don't edit `data/medhya_kb.xlsx` directly; write proposed
   rows to `data/proposed/<task>_<what>.csv` with the exact columns of the sheet tab (`TABS` in `pipeline/build_kb.py`).
   Agent rows have `status = draft` and `entered_by = agent`; only a person sets any other status.
3. **The app never gives a personal dose, a diagnosis, or claims beyond the cited sources** (HANDOFF §4).
4. Before handing work back: `python -m pytest` passes and `python pipeline/build_kb.py --check` shows 0 errors.
5. **Never commit:** `.env`, `private/`, `data/sources/`, `data/index/`, model weights, passwords or keys.
   Don't push, merge or tag unless asked.
6. When unsure, stop and ask.
