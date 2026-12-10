"""HTTP API for the Pramāṇa web app (React frontend in `web/`).

    uvicorn pramana.api:app --port 8000           # API only (frontend dev server proxies /api here)
    # production / Hugging Face Space: the same server also serves the built frontend from web/dist

Endpoints
    GET  /api/health          -> {"ok": true, "backend": ...}
    GET  /api/meta            -> demo questions, backend, cache info, disclaimer, credits
    POST /api/ask {question}  -> Answer (pramana.schema) as JSON; cached demo answers return instantly
    POST /api/ask/stream      -> the same answer as it is made, one JSON object per line (NDJSON):
                                 {"type": "start"|"progress"|"sentence"|"done", "data": …}; "done" holds the Answer

The API returns only what the pipeline produced; it adds no Ayurveda content of its own.
"""
from __future__ import annotations

import json
import os
import queue
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import cache
from .config import DISCLAIMER, ROOT, get_settings
from .graph import kb_status

WEB_DIST = Path(os.environ.get("PRAMANA_WEB_DIST", ROOT / "web" / "dist"))
MAX_QUESTION_CHARS = 500
CREDITS = ["AyurParam (BharatGen)", "Vaidyaratnam Ayurveda Research Institute (VARI)", "SARIT", "GRETIL",
           "e-Nighantu (NIIMH, CCRAS)", "NAMASTE (Ministry of Ayush)", "WHO IST Ayurveda"]

_engine = None
_engine_lock = threading.Lock()   # build the index / load the model once
_generate_lock = threading.Lock()  # one live answer at a time (CPU / single GPU)
_cache: tuple[dict, dict] | None = None


def engine():
    """Load the verse index and the LLM once (texts are downloaded at start-up on the Space)."""
    global _engine
    with _engine_lock:
        if _engine is None:
            from . import index, llm
            index.get_index()   # downloads the texts first when PRAMANA_FETCH_TEXTS=1
            _engine = llm.get_llm()
    return _engine


def _warm() -> None:
    """Background start-up: index, facts and retriever caches first (seconds), then the model (minutes on CPU).
    Without this the first live question pays the whole cold start (6.8 s of retrieval on the HPC)."""
    from .pipeline import warm_up
    secs = warm_up()
    print(f"[pramana] index and facts warm in {secs}s; loading the model", flush=True)
    engine()
    _ready.set()
    print("[pramana] ready", flush=True)


_ready = threading.Event()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if os.environ.get("PRAMANA_WARMUP", "1") == "1":
        threading.Thread(target=_warm, name="pramana-warmup", daemon=True).start()
    yield


app = FastAPI(title="Pramāṇa API", docs_url="/api/docs", openapi_url="/api/openapi.json", lifespan=lifespan)


def cached() -> tuple[dict, dict]:
    global _cache
    if _cache is None:
        _cache = cache.load()
    return _cache


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)


@app.get("/api/health")
def health():
    kb = kb_status(open_kb=False)
    return {"ok": True, "backend": get_settings().llm, "facts": kb["backend"], "facts_reason": kb["reason"],
            "ready": _ready.is_set() or _engine is not None}


@app.get("/api/meta")
def meta():
    m, answers = cached()
    s = get_settings()
    return {
        "backend": s.llm,
        "verify": s.verify,
        "facts": (kb := kb_status())["backend"],
        "facts_reason": kb["reason"],
        "demo_questions": [{**q, "cached": cache.key(q["question"]) in answers} for q in cache.demo_questions()],
        # only what a visitor needs: never the worker URL or the model's folder on the HPC
        "cache": {k: v for k, v in m.items() if k != "llm"} | {"llm": {k: v for k, v in m.get("llm", {}).items()
                                                                     if k in ("backend", "model", "revision", "device")}},
        "live_answers": live_answers(),
        "disclaimer": DISCLAIMER,
        "credits": CREDITS,
        "slow_live": s.llm in ("local", "remote"),
    }


OFFLINE_NOTICE = ("Live answers need the AyurParam model, which is not running on this server. Shown here: the "
                  "source passages Pramāṇa found and its safety checks. The demo questions have full checked answers.")
FAILED_NOTICE = ("The AyurParam model could not be reached just now, so no answer was generated. Shown here: the "
                 "source passages Pramāṇa found and its safety checks.")
BUSY_NOTICE = ("The model is answering another question. Shown here: the source passages Pramāṇa found and its "
               "safety checks. Try again in a minute for a generated answer.")


def live_answers() -> bool:
    """A generated answer is shown only from a real model. The mock backend stitches evidence lines together,
    which looks like an answer but is not one, so the public server shows the evidence instead (review, 10 Dec
    2026). PRAMANA_MOCK_ANSWERS=1 keeps the mock answers for development."""
    s = get_settings()
    return s.llm != "mock" or os.environ.get("PRAMANA_MOCK_ANSWERS") == "1"


def _evidence_only(q: str, notice: str) -> dict:
    from .llm import MockLLM
    from .pipeline import answer
    return {**answer(q, llm=MockLLM(), evidence_only=True, notice=notice).to_dict(), "built_with": ""}


def _cached_answer(q: str) -> dict | None:
    m, answers = cached()
    hit = answers.get(cache.key(q))
    if not hit:
        return None
    from . import verify
    verify.explain(hit.verified + hit.unverified, hit.evidence)   # older cache files have no explanations
    llm_meta = m.get("llm", {})
    return {**hit.to_dict(), "built_with": f"{llm_meta.get('backend', '?')} on "
                                           f"{llm_meta.get('device', 'unknown device')}"}


@app.post("/api/ask")
def ask(req: AskRequest):
    q = req.question.strip()
    if not q:
        raise HTTPException(422, "Empty question")
    hit = _cached_answer(q)
    if hit:
        return hit
    if not live_answers():
        return _evidence_only(q, OFFLINE_NOTICE)
    from .pipeline import answer
    try:
        llm = engine()
    except Exception as e:  # noqa: BLE001 - e.g. the remote worker's settings are wrong
        print(f"[pramana] model unavailable: {e!r}", flush=True)
        return _evidence_only(q, FAILED_NOTICE)
    if not _generate_lock.acquire(timeout=float(os.environ.get("PRAMANA_QUEUE_SECONDS", 20))):
        return _evidence_only(q, BUSY_NOTICE)
    try:
        res = answer(q, llm=llm)
    except Exception as e:  # noqa: BLE001 - worker down / timed out: never a bare 500 for the visitor
        print(f"[pramana] live answer failed: {e!r}", flush=True)
        return _evidence_only(q, FAILED_NOTICE)
    finally:
        _generate_lock.release()
    return {**res.to_dict(), "built_with": ""}


def _line(kind: str, data) -> str:
    return json.dumps({"type": kind, "data": data}, ensure_ascii=False) + "\n"


@app.post("/api/ask/stream")
def ask_stream(req: AskRequest):
    """Like /api/ask, but sends the evidence as soon as it is found and each checked sentence as soon as AyurParam
    writes it (AyurParam takes ~20 s for a whole answer on a laptop GPU). The last line is always "done"."""
    q = req.question.strip()
    if not q:
        raise HTTPException(422, "Empty question")

    def single(answer_dict: dict):
        yield _line("done", answer_dict)

    hit = _cached_answer(q)
    if hit:
        return StreamingResponse(single(hit), media_type="application/x-ndjson")
    if not live_answers():
        return StreamingResponse(single(_evidence_only(q, OFFLINE_NOTICE)), media_type="application/x-ndjson")

    def events():
        try:
            llm = engine()
        except Exception as e:  # noqa: BLE001
            print(f"[pramana] model unavailable: {e!r}", flush=True)
            yield _line("done", _evidence_only(q, FAILED_NOTICE))
            return
        if not _generate_lock.acquire(timeout=float(os.environ.get("PRAMANA_QUEUE_SECONDS", 20))):
            yield _line("done", _evidence_only(q, BUSY_NOTICE))
            return
        out: queue.Queue = queue.Queue()

        def work():   # runs on its own thread, so a visitor who closes the page cannot leave the GPU lock taken
            from .pipeline import answer
            try:
                res = answer(q, llm=llm, on_event=lambda kind, data: out.put(_line(kind, data)))
                out.put(_line("done", {**res.to_dict(), "built_with": ""}))
            except Exception as e:  # noqa: BLE001
                print(f"[pramana] live answer failed: {e!r}", flush=True)
                out.put(_line("done", _evidence_only(q, FAILED_NOTICE)))
            finally:
                _generate_lock.release()
                out.put(None)

        threading.Thread(target=work, name="pramana-answer", daemon=True).start()
        while (item := out.get()) is not None:
            yield item

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---- built React frontend (web/dist), served from the same origin -------------------------------------------
if WEB_DIST.is_dir():
    if (WEB_DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404)
        f = (WEB_DIST / path).resolve()
        if path and f.is_file() and WEB_DIST.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(WEB_DIST / "index.html")


def main():
    import uvicorn
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8000)))


if __name__ == "__main__":
    main()
