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
import time
from contextlib import asynccontextmanager
from pathlib import Path

import anyio
from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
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

MAX_BODY_BYTES = 16 * 1024          # a question is at most 500 characters; anything bigger is refused (413)
ENGINE_RETRY_SECONDS = 60          # after a failed model load, visitors get source passages for this long

_engine = None
_engine_error: tuple[float, str] | None = None   # (time, reason) of the last failed load
_engine_lock = threading.Lock()   # build the index / load the model once
_generate_lock = threading.Lock()  # one live answer at a time (CPU / single GPU)
_cache: tuple[dict, dict] | None = None


class EngineLoading(RuntimeError):
    """The model is still loading (minutes for a local model): the visitor gets source passages instead of a hang."""


def _seconds(name: str, default: float) -> float:
    """A wait time from the environment; a typo gives the default instead of a 500 on every question."""
    try:
        v = float(os.environ.get(name, default))
    except ValueError:
        return default
    return v if 0 <= v < 3600 else default


def _load_engine():
    global _engine, _engine_error
    if _engine is None:
        from . import index, llm
        index.get_index()   # downloads the texts first when PRAMANA_FETCH_TEXTS=1
        try:
            _engine = llm.get_llm()
            _engine_error = None
        except Exception as e:
            _engine_error = (time.time(), repr(e))
            raise
    return _engine


def engine():
    """Load the verse index and the LLM once (texts are downloaded at start-up on the Space). A request waits at
    most PRAMANA_ENGINE_WAIT seconds for a load that is already running (the start-up thread loading AyurParam),
    and a load that failed is not retried by every visitor (a local model takes minutes to fail)."""
    if _engine is not None:
        return _engine
    if _engine_error and time.time() - _engine_error[0] < ENGINE_RETRY_SECONDS:
        raise RuntimeError(f"model failed to load: {_engine_error[1]}")
    if not _engine_lock.acquire(timeout=_seconds("PRAMANA_ENGINE_WAIT", 10)):
        raise EngineLoading("the model is still loading")
    try:
        return _load_engine()
    finally:
        _engine_lock.release()


def _warm() -> None:
    """Background start-up: index, facts and retriever caches first (seconds), then the model (minutes on CPU).
    Without this the first live question pays the whole cold start (6.8 s of retrieval on the HPC).
    A model that fails to load is logged; the site still serves cached answers and source passages."""
    from .pipeline import warm_up
    secs = warm_up()
    print(f"[pramana] index and facts warm in {secs}s; loading the model", flush=True)
    try:
        with _engine_lock:
            _load_engine()
        print("[pramana] ready", flush=True)
    except Exception as e:  # noqa: BLE001 - e.g. CUDA out of memory, wrong PRAMANA_REMOTE_URL
        print(f"[pramana] ready WITHOUT the model (it failed to load: {e!r}); serving source passages", flush=True)
    _ready.set()


_ready = threading.Event()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if os.environ.get("PRAMANA_WARMUP", "1") == "1":
        threading.Thread(target=_warm, name="pramana-warmup", daemon=True).start()
    yield


app = FastAPI(title="Pramāṇa API", docs_url="/api/docs", openapi_url="/api/openapi.json", lifespan=lifespan)


class _BodyLimit:
    """Refuse request bodies over MAX_BODY_BYTES (413) before they are read into memory (512 MB on the free host):
    by Content-Length, and by counting the bytes of a chunked body as it arrives."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        for k, v in scope.get("headers", []):
            if k == b"content-length" and (not v.isdigit() or int(v) > MAX_BODY_BYTES):
                body = b'{"detail":"Request too large"}'
                await send({"type": "http.response.start", "status": 413, "headers": [
                    (b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
                return await send({"type": "http.response.body", "body": body})
        seen = 0

        async def limited():
            nonlocal seen
            msg = await receive()
            if msg["type"] == "http.request":
                seen += len(msg.get("body", b""))
                if seen > MAX_BODY_BYTES:
                    raise HTTPException(413, "Request too large")
            return msg

        await self.app(scope, limited, send)


app.add_middleware(_BodyLimit)


def cached() -> tuple[dict, dict]:
    global _cache
    if _cache is None:
        m, answers = cache.load()
        try:   # older cache files have no explanations: fill them once here, not on every request (and thread)
            from . import verify
            for hit in answers.values():
                verify.explain(hit.verified + hit.unverified, hit.evidence)
        except Exception as e:  # noqa: BLE001 - explanations are extra; the cached answers still show
            print(f"[pramana] cached answers not explained ({e!r})", flush=True)
        _cache = (m, answers)
    return _cache


def _kb_status(open_kb: bool) -> dict:
    try:
        return kb_status(open_kb=open_kb)
    except Exception as e:  # noqa: BLE001 - PRAMANA_KB=neo4j with AuraDB down must not break the whole page
        print(f"[pramana] facts backend unavailable: {e!r}", flush=True)
        return {"backend": "unavailable", "reason": type(e).__name__}


def _public_model(name) -> str:
    """The model's name for visitors: a weights folder (e.g. /scratch/<user>/models/AyurParam) shows only its last
    part, so no user name or HPC path reaches the page."""
    name = str(name or "")
    if name.startswith(("/", "~", ".", "\\")) or "\\" in name or name.count("/") > 1 or ":" in name:
        return name.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    return name


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=MAX_QUESTION_CHARS)


@app.get("/api/health")
def health():
    kb = _kb_status(open_kb=False)
    return {"ok": True, "backend": get_settings().llm, "facts": kb["backend"], "facts_reason": kb["reason"],
            "ready": _ready.is_set() or _engine is not None}


@app.get("/api/meta")
def meta():
    m, answers = cached()
    s = get_settings()
    return {
        "backend": s.llm,
        "verify": s.verify,
        "facts": (kb := _kb_status(open_kb=True))["backend"],
        "facts_reason": kb["reason"],
        "demo_questions": [{**q, "cached": cache.key(q["question"]) in answers} for q in cache.demo_questions()],
        # only what a visitor needs: never the worker URL or the model's folder on the HPC
        "cache": {k: v for k, v in m.items() if k != "llm"} | {"llm": {
            k: (_public_model(v) if k == "model" else v) for k, v in (m.get("llm") or {}).items()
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
LOADING_NOTICE = ("The AyurParam model is still starting up. Shown here: the source passages Pramāṇa found and its "
                  "safety checks. Try again in a minute for a generated answer.")
BUSY_NOTICE = ("The model is answering another question. Shown here: the source passages Pramāṇa found and its "
               "safety checks. Try again in a minute for a generated answer.")


def live_answers() -> bool:
    """A generated answer is shown only from a real model. The mock backend stitches evidence lines together,
    which looks like an answer but is not one, so the public server shows the evidence instead (review, 10 Dec
    2026). PRAMANA_MOCK_ANSWERS=1 keeps the mock answers for development."""
    s = get_settings()
    return s.llm != "mock" or os.environ.get("PRAMANA_MOCK_ANSWERS") == "1"


def _evidence_only(q: str, notice: str) -> dict:
    """Source passages and safety checks, no generated text. If even that fails (index or facts broken), an empty
    answer with the notice: the visitor always gets a well-formed answer, never a 500 or a stream without "done"."""
    from .llm import MockLLM
    try:
        from .pipeline import answer
        return {**answer(q, llm=MockLLM(), evidence_only=True, notice=notice).to_dict(), "built_with": ""}
    except Exception as e:  # noqa: BLE001
        print(f"[pramana] source passages failed too: {e!r}", flush=True)
        from .schema import Answer
        return {**Answer(question=q, backend="none", evidence_only=True, not_found=True, disclaimer=DISCLAIMER,
                         notice=notice + " The source search is not available just now either.").to_dict(),
                "built_with": ""}


def _model_or_notice() -> tuple[object, str]:
    """(the model, "") or (None, the notice to show instead)."""
    try:
        return engine(), ""
    except EngineLoading:
        return None, LOADING_NOTICE
    except Exception as e:  # noqa: BLE001 - e.g. the remote worker's settings are wrong
        print(f"[pramana] model unavailable: {e!r}", flush=True)
        return None, FAILED_NOTICE


def _cached_answer(q: str) -> dict | None:
    m, answers = cached()
    hit = answers.get(cache.key(q))
    if not hit:
        return None
    llm_meta = m.get("llm") or {}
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
    llm, notice = _model_or_notice()
    if llm is None:
        return _evidence_only(q, notice)
    if not _generate_lock.acquire(timeout=_seconds("PRAMANA_QUEUE_SECONDS", 20)):
        return _evidence_only(q, BUSY_NOTICE)
    try:
        res = answer(q, llm=llm)
    except Exception as e:  # noqa: BLE001 - worker down / timed out: never a bare 500 for the visitor
        print(f"[pramana] live answer failed: {e!r}", flush=True)
        res = None
    finally:
        _generate_lock.release()   # before the fallback search, so the next visitor's answer can start
    if res is None:
        return _evidence_only(q, FAILED_NOTICE)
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

    async def events():
        # An async generator, so that a visitor who closes the page cancels it at once (review, 12 Dec 2026): a sync
        # generator sat in a server thread waiting for the next sentence and was only closed after the whole answer,
        # so `left` was never set in time. Nothing blocking runs on the event loop; nothing is held across a cancel.
        llm, notice = await run_in_threadpool(_model_or_notice)
        if llm is None:
            yield _line("done", await run_in_threadpool(_evidence_only, q, notice))
            return
        deadline = time.monotonic() + _seconds("PRAMANA_QUEUE_SECONDS", 20)
        while not _generate_lock.acquire(blocking=False):   # polled: a cancelled wait can never leave it taken
            if time.monotonic() >= deadline:
                yield _line("done", await run_in_threadpool(_evidence_only, q, BUSY_NOTICE))
                return
            await anyio.sleep(0.1)
        out: queue.Queue = queue.Queue()
        left = threading.Event()   # set when the visitor closes the page: the answer stops after the current passage

        def work():   # runs on its own thread, so a visitor who closes the page cannot leave the GPU lock taken
            from .pipeline import answer
            res = None
            try:
                res = answer(q, llm=llm, on_event=lambda kind, data: out.put(_line(kind, data)), cancel=left.is_set)
                done = _line("done", {**res.to_dict(), "built_with": ""})
            except Exception as e:  # noqa: BLE001
                print(f"[pramana] live answer failed: {e!r}", flush=True)
                done = None
            finally:
                _generate_lock.release()
            try:
                if not left.is_set():
                    out.put(done or _line("done", _evidence_only(q, FAILED_NOTICE)))
            finally:
                out.put(None)

        threading.Thread(target=work, name="pramana-answer", daemon=True).start()
        finished = False
        try:
            while True:
                try:
                    item = out.get_nowait()
                except queue.Empty:
                    await anyio.sleep(0.05)
                    continue
                if item is None:
                    break
                yield item
            finished = True
        finally:
            if not finished:
                left.set()

    return StreamingResponse(events(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---- built React frontend (web/dist), served from the same origin -------------------------------------------
# index.html must never be cached: after a redeploy, a browser holding the old page would ask for asset files with
# old hashed names that no longer exist, and show a blank page. The hashed assets themselves never change.
NO_CACHE = {"Cache-Control": "no-cache"}
if WEB_DIST.is_dir() and (WEB_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path == "api" or path.startswith("api/"):
        raise HTTPException(404)
    root = WEB_DIST.resolve()
    index_html = root / "index.html"
    if not index_html.is_file():
        raise HTTPException(404)
    try:
        f = (root / path).resolve()
    except (ValueError, OSError):   # "/%00": a null byte in the path was a 500
        f = index_html
    if path and f.is_file() and root in f.parents and f != index_html:
        return FileResponse(f)
    return FileResponse(index_html, headers=NO_CACHE)


def main():
    import uvicorn
    uvicorn.run(app, host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 8000)))


if __name__ == "__main__":
    main()
