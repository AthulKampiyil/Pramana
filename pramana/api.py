"""HTTP API for the Pramāṇa web app (React frontend in `web/`).

    uvicorn pramana.api:app --port 8000           # API only (frontend dev server proxies /api here)
    # production / Hugging Face Space: the same server also serves the built frontend from web/dist

Endpoints
    GET  /api/health          -> {"ok": true, "backend": ...}
    GET  /api/meta            -> demo questions, backend, cache info, disclaimer, credits
    POST /api/ask {question}  -> Answer (pramana.schema) as JSON; cached demo answers return instantly

The API returns only what the pipeline produced; it adds no Ayurveda content of its own.
"""
from __future__ import annotations

import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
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
            if os.environ.get("PRAMANA_FETCH_TEXTS") == "1" and not index.INDEX_FILE.exists():
                from pipeline.paryaya import sources
                sources.ensure()
                index.build(verbose=False)
            index.get_index()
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
    kb = kb_status()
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
        "cache": m,
        "disclaimer": DISCLAIMER,
        "credits": CREDITS,
        "slow_live": s.llm == "local",
    }


@app.post("/api/ask")
def ask(req: AskRequest):
    q = req.question.strip()
    if not q:
        raise HTTPException(422, "Empty question")
    m, answers = cached()
    hit = answers.get(cache.key(q))
    if hit:
        llm_meta = m.get("llm", {})
        return {**hit.to_dict(), "built_with": f"{llm_meta.get('backend', '?')} on "
                                               f"{llm_meta.get('device', 'unknown device')}"}
    from .pipeline import answer
    llm = engine()
    with _generate_lock:
        res = answer(q, llm=llm)
    return {**res.to_dict(), "built_with": ""}


# ---- built React frontend (web/dist), served from the same origin -------------------------------------------
if WEB_DIST.is_dir():
    if (WEB_DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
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
