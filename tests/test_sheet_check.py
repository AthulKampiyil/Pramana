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
