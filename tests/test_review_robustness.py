"""Review 10 Dec 2026: downloads, index freshness, cache and config robustness, worker input checks."""
import json
import threading
import unicodedata
import urllib.request

import pytest

from pramana import cache, config


def test_cache_key_ignores_unicode_form():
    q = "Which form of Guḍūcī is used for memory?"
    assert cache.key(unicodedata.normalize("NFD", q)) == cache.key(q)


def test_cache_with_unknown_fields_still_loads(tmp_path):
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"meta": {}, "answers": {"q": {"question": "q", "new_field": 1,
                                                           "evidence": [{"eid": "E1", "kind": "verse", "source_id": "CS", "source_name": "C", "ref": "1", "x": 2}]}}}))
    _m, answers = cache.load(f)
    assert answers["q"].evidence[0].eid == "E1"


def test_broken_cache_file_does_not_stop_the_site(tmp_path):
    f = tmp_path / "c.json"
    f.write_text("{not json")
    assert cache.load(f) == ({}, {})


@pytest.mark.parametrize("var,val,attr,expect", [("PRAMANA_TOP_K", "0", "top_k", 1),
                                                 ("PRAMANA_TOP_K", "-3", "top_k", 1),
                                                 ("PRAMANA_MAX_NEW_TOKENS", "-5", "max_new_tokens", 16),
                                                 ("PRAMANA_COMPACT_CHARS", "0", "compact_chars", 80),
                                                 ("PRAMANA_LOAD_4BIT", "on", "load_4bit", True)])
def test_settings_are_kept_in_range(monkeypatch, var, val, attr, expect):
    monkeypatch.setenv(var, val)
    assert getattr(config.get_settings(), attr) == expect


def test_one_failing_download_does_not_stop_the_others(monkeypatch, tmp_path):
    from pipeline.paryaya import sources
    monkeypatch.setattr(sources, "SRC_DIR", tmp_path)
    monkeypatch.setattr(sources, "time", type("T", (), {"sleep": staticmethod(lambda s: None)}))
    got = []

    def fake(url, p, tries=3):
        if "namaste" in url:
            raise OSError("502")
        p.write_bytes(b"ok")
        got.append(p.name)
    monkeypatch.setattr(sources, "_download", fake)
    failed = sources.ensure()
    assert failed == ["namaste/ayu_sat_table_combined.xlsx"]
    assert "mw.txt" in got


def test_index_is_rebuilt_when_the_texts_change(monkeypatch, tmp_path):
    from pramana import index
    monkeypatch.setattr(index, "INDEX_DIR", tmp_path)
    monkeypatch.setattr(index, "INDEX_FILE", tmp_path / "verses.pkl")
    monkeypatch.setattr(index, "SOURCES_DIR", tmp_path / "src")
    index.get_index.cache_clear()
    builds = []
    real = index.build
    monkeypatch.setattr(index, "build", lambda **k: builds.append(1) or real(**k))
    index.get_index(); index.get_index.cache_clear()
    index.get_index(); index.get_index.cache_clear()     # same texts: loaded, not rebuilt
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "new.txt").write_text("x")
    index.get_index(); index.get_index.cache_clear()     # a text appeared: rebuilt
    assert len(builds) == 2


def test_fetch_texts_downloads_before_the_first_build(monkeypatch, tmp_path):
    from pipeline.paryaya import sources
    from pramana import index
    monkeypatch.setattr(index, "INDEX_DIR", tmp_path)
    monkeypatch.setattr(index, "INDEX_FILE", tmp_path / "verses.pkl")
    monkeypatch.setenv("PRAMANA_FETCH_TEXTS", "1")
    calls = []
    monkeypatch.setattr(sources, "ensure", lambda **k: calls.append(k) or [])
    index.get_index.cache_clear()
    index.get_index()
    index.get_index.cache_clear()
    assert calls and calls[0]["names"] == sources.INDEX_TEXTS


@pytest.fixture
def worker():
    from pramana.llm import MockLLM
    from pramana.worker import make_server
    srv = make_server(MockLLM(), "127.0.0.1", 0, token="secret")
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def _post(url, body: bytes, token="secret"):
    req = urllib.request.Request(url + "/generate", data=body, method="POST",
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def test_worker_rejects_bad_input_with_json_errors(worker):
    assert _post(worker, b"[1, 2]") == 400
    assert _post(worker, b'"text"') == 400
    assert _post(worker, b'{"prompt": "x"}', token="wrong") == 401
    assert _post(worker, b'{"prompt": "TASK: plain"}') == 200


def test_review_sheet_has_a_row_per_sentence(tmp_path):
    import pandas as pd
    from pramana.llm import MockLLM
    from pramana.pipeline import answer
    a = answer("Which form of Guḍūcī is used for memory?", llm=MockLLM())
    f = tmp_path / "c.json"
    cache.save([a], {"status": "test"}, f)
    out = cache.review_sheet(f)
    df = pd.read_excel(out, "sentences")
    assert len(df) == len(a.verified) + len(a.unverified)
    assert "BAMS_correct (yes/no/partly)" in df.columns
    assert len(pd.read_excel(out, "questions")) == 1
