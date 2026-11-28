"""The data sheet must pass build_kb.py's validation (same as `python pipeline/build_kb.py --check`)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import build_kb  # noqa: E402


def test_sheet_has_no_errors():
    data = build_kb.load_sheet(build_kb.DEFAULT_SHEET)
    errors, _warnings, _vocab = build_kb.validate(data)
    assert errors == [], "\n".join(errors)


def test_validation_catches_unknown_herb():
    """Guard that the check really works: a row with an unknown dravya_id must give an error."""
    data = build_kb.load_sheet(build_kb.DEFAULT_SHEET)
    data["properties"].loc[0, "dravya_id"] = "not_a_herb"
    errors, _warnings, _vocab = build_kb.validate(data)
    assert any("unknown dravya_id 'not_a_herb'" in e for e in errors)


def test_cautions_tab_is_optional_and_checked():
    """A `cautions` tab (PLAN §4) is validated when present: the proposed draft rows pass, a bad row fails."""
    import pandas as pd
    data = build_kb.load_sheet(build_kb.DEFAULT_SHEET)
    assert "cautions" not in data or build_kb.validate(data)[0] == []
    data["cautions"] = pd.read_csv(ROOT / "data" / "proposed" / "pramana_cautions.csv", dtype=str).fillna("")
    errors, _w, _v = build_kb.validate(data)
    assert errors == [], "\n".join(errors)
    data["cautions"].loc[0, "dravya_id"] = "not_a_herb"
    data["cautions"].loc[1, "status"] = ""
    errors, _w, _v = build_kb.validate(data)
    assert any("cautions row 2: unknown dravya_id" in e for e in errors)
    assert any("cautions row 3: empty status" in e for e in errors)
