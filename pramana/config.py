"""Settings from environment variables (and `.env` if present). Every name is listed in `.env.example`."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SHEET = DATA / "medhya_kb.xlsx"
SYNONYM_CANDIDATES = DATA / "synonym_candidates.xlsx"
PROPOSED = DATA / "proposed"
INDEX_DIR = DATA / "index"
CACHE_DIR = DATA / "cache"
SOURCES_DIR = DATA / "sources"
MODELS_DIR = ROOT / "models"

DISCLAIMER = "For study and reference. Consult a qualified Vaidya before any use."


def _load_dotenv(path: Path = ROOT / ".env") -> None:
    """Minimal .env reader (no extra dependency). Real environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("export "):
            line = line[7:].lstrip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip()
        if v[:1] in ('"', "'") and v[1:].find(v[0]) >= 0:   # quoted: the text between the quotes, as written
            v = v[1:1 + v[1:].find(v[0])]
        else:   # unquoted: "PRAMANA_LLM=local  # GPU laptop" means "local", as in a shell
            v = v.split(" #", 1)[0].split("\t#", 1)[0].strip()
        os.environ.setdefault(k.strip(), v)


def _int(name: str, default: int, lo: int = 1, hi: int = 1_000_000) -> int:
    """An integer setting, kept in [lo, hi]; a typo falls back to the default."""
    try:
        v = int(os.environ.get(name, default))
    except ValueError:
        v = default
    return max(lo, min(hi, v))


@dataclass
class Settings:
    llm: str = "mock"                    # mock | local | remote
    model: str = "bharatgenai/AyurParam"
    model_revision: str | None = None    # pin after the first HPC/Colab run
    model_path: str | None = None        # local folder with the weights (HPC without internet)
    load_4bit: bool = False
    # 6 GB laptop GPUs: the model's layers in full bf16 on the GPU (3.7 GB), the two 256k-word vocabulary tables on
    # the CPU (1 GB each). Same answers as the full model at ~15 s each on an RTX 3050 (10 Dec 2026).
    vocab_on_cpu: bool = False
    # answer: one prompt with all the evidence (default) | passages: one short prompt per evidence item, each
    # sentence written from a single passage (easier for a 2.9B model; see pipeline.passage_answer)
    answer_mode: str = "passages"
    device: str = "auto"                 # auto | cpu | cuda
    max_new_tokens: int = 200           # 4 short sentences; fewer tokens = faster without the KV cache
    context_tokens: int = 2048           # AyurParam's context: prompt + answer together (model card)
    max_prompt_tokens: int = 1600        # prompt budget; evidence is shortened / dropped to fit (PLAN §3.4.4)
    remote_url: str = ""
    remote_token: str = ""
    remote_timeout: int = 180            # seconds; a stuck worker must not hold the public site for 10 minutes
    worker_host: str = "127.0.0.1"
    worker_port: int = 8765
    embed_model: str = ""                # empty = BM25 only
    verify: str = "overlap"              # overlap | llm
    top_k: int = 8
    evidence_style: str = "compact"      # compact (top 5, English only, 350 chars) | full (AyurParam: compact)
    compact_k: int = 5
    compact_chars: int = 350
    neo4j_uri: str = ""
    neo4j_user: str = "neo4j"
    neo4j_password: str = ""
    neo4j_database: str = "neo4j"
    kb: str = "auto"                     # auto (Neo4j if configured, else sheet) | neo4j (fail if unreachable) | sheet
    hindi: str = "translate"             # translate (answer + verify in English, then translate) | direct (answer in Hindi)
    extra: dict = field(default_factory=dict)

    @property
    def prompt_budget(self) -> int:
        """Prompt tokens allowed: the setting, but never more than the context minus the answer (and a margin)."""
        return max(64, min(self.max_prompt_tokens, self.context_tokens - self.max_new_tokens - 32))

    @property
    def use_graph(self) -> bool:
        return self.kb != "sheet" and bool(self.neo4j_uri and self.neo4j_password)


def get_settings(**overrides) -> Settings:
    _load_dotenv()
    e = os.environ.get
    s = Settings(
        llm=e("PRAMANA_LLM", "mock").strip().lower(),
        model=e("PRAMANA_MODEL", "bharatgenai/AyurParam"),
        model_revision=e("PRAMANA_MODEL_REVISION") or None,
        model_path=e("PRAMANA_MODEL_PATH") or None,
        load_4bit=e("PRAMANA_LOAD_4BIT", "0").lower() in ("1", "true", "yes", "on"),
        vocab_on_cpu=e("PRAMANA_VOCAB_ON_CPU", "0").lower() in ("1", "true", "yes", "on"),
        device=e("PRAMANA_DEVICE", "auto").strip().lower(),
        max_new_tokens=_int("PRAMANA_MAX_NEW_TOKENS", 200, 16, 2048),
        context_tokens=_int("PRAMANA_CONTEXT_TOKENS", 2048, 256),
        max_prompt_tokens=_int("PRAMANA_MAX_PROMPT_TOKENS", 1600, 128),
        remote_url=e("PRAMANA_REMOTE_URL", "").rstrip("/"),
        remote_token=e("PRAMANA_REMOTE_TOKEN", ""),
        remote_timeout=_int("PRAMANA_REMOTE_TIMEOUT", 180, 5, 900),
        worker_host=e("PRAMANA_WORKER_HOST", "127.0.0.1"),
        worker_port=_int("PRAMANA_WORKER_PORT", 8765, 1, 65535),
        embed_model=e("PRAMANA_EMBED_MODEL", ""),
        verify=e("PRAMANA_VERIFY", "overlap").strip().lower(),
        top_k=_int("PRAMANA_TOP_K", 8, 1, 50),
        evidence_style=e("PRAMANA_EVIDENCE", "compact").strip().lower(),
        answer_mode=e("PRAMANA_ANSWER_MODE", "passages").strip().lower(),
        compact_k=_int("PRAMANA_COMPACT_K", 5, 1, 50),
        compact_chars=_int("PRAMANA_COMPACT_CHARS", 350, 80, 5000),
        neo4j_uri=e("NEO4J_URI", ""),
        neo4j_user=e("NEO4J_USER") or e("NEO4J_USERNAME") or "neo4j",
        neo4j_password=e("NEO4J_PASSWORD", ""),
        neo4j_database=e("NEO4J_DATABASE", "neo4j"),
        kb=e("PRAMANA_KB", "auto").strip().lower(),
        hindi=e("PRAMANA_HINDI", "translate").strip().lower(),
    )
    for k, v in overrides.items():
        setattr(s, k, v)
    return s
