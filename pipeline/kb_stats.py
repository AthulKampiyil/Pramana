"""Print a status report of the knowledge-base sheet (row counts, statuses, coverage).

    python pipeline/kb_stats.py                       # print Markdown to the screen
    python pipeline/kb_stats.py --out docs/status/baseline_2026-12.md

No database needed: it reads data/medhya_kb.xlsx (or --sheet) and uses build_kb.py's checks.
Rerun it at the end of every cycle to measure progress.
"""
import argparse
import datetime
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_kb  # noqa: E402

PROPS = ["rasa", "guna", "virya", "vipaka", "prabhava", "karma", "dosha_karma"]


def md_table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def report(sheet):
    data = build_kb.load_sheet(sheet)
    errors, warnings, _ = build_kb.validate(data)
    dravyas = data["dravyas"]
    core = [r.dravya_id for r in dravyas.itertuples() if r.core == "yes"]
    other = [r.dravya_id for r in dravyas.itertuples() if r.core != "yes"]
    tabs = list(build_kb.CLAIM_TABS)
    statuses = sorted({s for t in tabs for s in data[t]["status"] if s})
    lines = [f"# KB status report ({datetime.date.today().isoformat()})", "",
             f"Sheet: `{Path(sheet).name}` · check: **{len(errors)} errors**, {len(warnings)} warnings", ""]

    lines += ["## Rows per herb and tab", ""]
    rows = []
    for d in core + other:
        rows.append([d + ("" if d in core else " (not core)")] +
                    [int((data[t]["dravya_id"] == d).sum()) for t in tabs])
    rows.append(["**total**"] + [len(data[t]) for t in tabs])
    lines += [md_table(["herb"] + tabs, rows), ""]

    lines += ["## Rows per status", ""]
    rows = [[t] + [Counter(data[t]["status"]).get(s, 0) for s in statuses] for t in tabs]
    lines += [md_table(["tab"] + statuses, rows), ""]

    lines += ["## Property coverage: number of distinct sources (core herbs)", "",
              "0 = no value recorded from any source (a gap). Target: rasa, guna, virya, vipaka from ≥ 3 sources.", ""]
    p = data["properties"]
    rows = []
    for d in core:
        sub = p[p["dravya_id"] == d]
        rows.append([d] + [sub[sub["property_type"] == t]["source_id"].nunique() for t in PROPS])
    lines += [md_table(["herb"] + PROPS, rows), ""]

    lines += ["## Property rows per source", ""]
    rows = [[s, n] for s, n in Counter(p["source_id"]).most_common()]
    lines += [md_table(["source_id", "rows"], rows), ""]

    lines += ["## Warnings by kind", ""]
    kinds = Counter(w.split(": ", 1)[1] if ": " in w else w for w in warnings)
    lines += [md_table(["warning", "count"], [[k, n] for k, n in kinds.most_common()]), ""]
    if errors:
        lines += ["## Errors", ""] + [f"- {e}" for e in errors] + [""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sheet", default=str(build_kb.DEFAULT_SHEET))
    ap.add_argument("--out", help="write the report to this Markdown file")
    args = ap.parse_args()
    text = report(args.sheet)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
