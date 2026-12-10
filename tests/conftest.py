"""Every test runs on the spreadsheet and the mock model, whatever the developer's .env says, and builds its verse
index in a temporary folder (review, 10 Dec 2026: a .env with PRAMANA_KB=neo4j made the suite need AuraDB)."""
import os

import pytest


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch):
    from pramana import config
    monkeypatch.setattr(config, "_load_dotenv", lambda *a, **k: None)
    for k in list(os.environ):
        if k.startswith(("PRAMANA_", "NEO4J_")) and not k.startswith(("NEO4J_TEST_", "KB_TEST")):
            monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PRAMANA_WARMUP", "0")
    # most tests use fake models written for the one-prompt design; test_passages.py covers the default (passages)
    monkeypatch.setenv("PRAMANA_ANSWER_MODE", "answer")
    # the IKS Guḍūcī rows (data/proposed/iks_*.csv) are tested on their own; other tests use the sheet alone
    monkeypatch.setenv("PRAMANA_IKS_DATA", "0")
    yield
