"""One interface to AyurParam, three backends.

    mock    deterministic replies built only from the evidence in the prompt (tests, laptops, no download)
    local   Hugging Face Transformers on this machine (HPC GPU node, Colab, or CPU)
    remote  HTTP call to `python -m pramana.worker` running on a GPU (HPC via SSH tunnel, or Colab)

    from pramana.llm import get_llm
    llm = get_llm()            # backend from PRAMANA_LLM
    text = llm.generate(prompt)
"""
from __future__ import annotations

import json
from pathlib import Path
import logging
import math
import re
import time
import urllib.error
import urllib.request
from functools import lru_cache

from .config import Settings, get_settings

log = logging.getLogger("pramana.llm")


def estimate_tokens(text: str) -> int:
    """Conservative token estimate when the real tokenizer is not loaded (mock backend, tests, old workers).

    English runs at ~4 characters per token; Devanagari and IAST diacritics cost more. Taking the larger of
    characters/3 and UTF-8 bytes/4 over-counts both, so a prompt that fits by this estimate fits for real.
    """
    return max(math.ceil(len(text) / 3), math.ceil(len(text.encode("utf-8")) / 4))


class LLM:
    name = "base"

    def generate(self, prompt: str, max_new_tokens: int | None = None, system: str | None = None) -> str:
        raise NotImplementedError

    def count_tokens(self, prompt: str, system: str | None = None) -> int:
        """Tokens the model will see for this prompt (with AyurParam's tags and the system text)."""
        return estimate_tokens(format_ayurparam(prompt, system))

    @property
    def exact_tokens(self) -> bool:
        """True when count_tokens uses AyurParam's own tokenizer, False when it estimates."""
        return False

    def info(self) -> dict:
        return {"backend": self.name}


# ----------------------------------------------------------------------------------------------- mock
_EV_LINE = re.compile(r"^(?:<context>\s*)?\[(E\d+)\]\s*(.+?)\s*\|\s*English:\s*(.*)$", re.M)


class MockLLM(LLM):
    """Never invents content: answers are stitched from the English evidence lines in the prompt.

    Recognises the task by the marker line `TASK: <name>` that prompts.py puts in every prompt.
    """
    name = "mock"

    def generate(self, prompt: str, max_new_tokens: int | None = None, system: str | None = None) -> str:
        task = re.search(r"^TASK:\s*(\w+)", prompt, re.M)
        task = task.group(1) if task else "plain"
        if task == "answer":
            return self._answer(prompt)
        if task == "support":
            return "YES" if "SUPPORTED-HINT: yes" in prompt else "NO"
        if task == "safety":
            return "NONE"
        if task == "passage":   # the passage's own English, shortened: never new content
            lines = _EV_LINE.findall(prompt)
            if not lines or not lines[0][2].strip():
                return "NONE"
            return re.sub(r"(?<=[^\s.])\.(?=\s|$)", ";", lines[0][2].strip()).strip(" ;")[:200]
        if task == "to_english":   # the mock cannot translate: the question goes on as it is
            m = re.search(r"Question:\s*(.*?)\s*<assistant>", prompt, re.S)
            return m.group(1) if m else ""
        if task == "translate":   # the mock cannot translate: it returns the English, which translate.py then keeps
            m = re.search(r"Sentence:\s*(.*?)\s*<assistant>", prompt, re.S)
            return m.group(1) if m else ""
        return "[mock backend] AyurParam is not loaded, so no plain answer was generated."

    @staticmethod
    def _answer(prompt: str) -> str:
        lines = _EV_LINE.findall(prompt)
        if not lines:
            return "This is not found in the texts available to Pramāṇa."
        out = []
        for eid, head, english in lines[:5]:
            # one sentence per evidence item: the English meaning (or listed facts), shortened, no inner full stops
            english = re.sub(r"(?<=[^\s.])\.(?=\s|$)", ";", english.strip()).strip(" ;")[:300]
            if not english:
                continue
            out.append(f"According to {head}: {english}. [{eid}]")
        return " ".join(out) or "This is not found in the texts available to Pramāṇa."


# ------------------------------------------------------------------------------------- prompt format
# AyurParam's own tags (model card): generic "<user> … <assistant>"; context-based QA
# "<context> … <user> … <assistant>". The `TASK:` line is only for the mock backend and logs.
TAGS = ("<context>", "<user>", "<assistant>", "<system_prompt>", "<actual_response>", "</actual_response>")


def format_ayurparam(prompt: str, system: str | None = None) -> str:
    nl = "\n"
    body = nl.join(line for line in prompt.splitlines() if not line.startswith("TASK:")).strip()
    if "<context>" in body and "<assistant>" in body:
        if not system:
            return body
        tag = "<context> " if "<context> " in body else "<context>"
        return body.replace(tag, "<context> " + system + nl, 1)
    sys_part = system + nl if system else ""
    if body.startswith("<user>") and body.endswith("<assistant>"):
        # already a generic turn (the translate prompt): wrapping it again gave "<user> <user> … <assistant>
        # <assistant>", and AyurParam replied with nothing (HPC, 7 Dec 2026)
        return body.replace("<user> ", "<user> " + sys_part, 1) if sys_part else body
    return f"<user> {sys_part}{body} <assistant>"


def clean_reply(text: str) -> str:
    """Cut the reply at the next turn tag and drop the answer-wrapper tags if the model emits them."""
    for t in ("<user>", "<context>"):
        if t in text:
            text = text.split(t, 1)[0]
    for t in TAGS:
        text = text.replace(t, " ")
    return " ".join(text.split())


# ---------------------------------------------------------------------------------------------- local
def _on_cpu(mod, out_device: str):
    """Keep `mod` (an embedding or the output layer) on the CPU in float32; it takes and returns tensors on
    `out_device`. One token's output layer is ~0.5 GFLOP, milliseconds on a laptop CPU."""
    import torch

    class OnCpu(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.mod = mod.to("cpu", torch.float32)

        def forward(self, x):
            x = x.to("cpu") if not x.is_floating_point() else x.to("cpu", torch.float32)
            return self.mod(x).to(out_device, torch.bfloat16)

    return OnCpu()


class LocalLLM(LLM):
    """AyurParam through Transformers. Loads once; uses the GPU when there is one."""
    name = "local"

    def __init__(self, s: Settings):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.s = s
        src = s.model_path or s.model
        kw = {"trust_remote_code": True}
        if s.model_revision and not s.model_path:
            kw["revision"] = s.model_revision
        cuda = torch.cuda.is_available() and s.device != "cpu"
        self.device = "cuda" if cuda else "cpu"
        t0 = time.time()
        # as in the model card: tokenizer without remote code, model with it
        self.tok = AutoTokenizer.from_pretrained(src, **{k: v for k, v in kw.items() if k != "trust_remote_code"})
        mkw = dict(kw)
        if s.vocab_on_cpu and cuda:
            mkw.update(torch_dtype=torch.bfloat16, low_cpu_mem_usage=True)   # load on the CPU, then split
        elif s.load_4bit and cuda:
            from transformers import BitsAndBytesConfig
            mkw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.bfloat16,
                                                            bnb_4bit_quant_type="nf4")
            mkw["device_map"] = "auto"
            # the parts 4-bit does not shrink (the 256k-word embedding and output layer) would otherwise load in
            # float32, as stored: 2 GB each, which does not fit a 6 GB laptop GPU (tested 10 Dec 2026, RTX 3050)
            mkw["torch_dtype"] = torch.bfloat16
        else:
            mkw["torch_dtype"] = torch.bfloat16 if cuda else torch.float32
        self.model = AutoModelForCausalLM.from_pretrained(src, **mkw)
        if s.vocab_on_cpu and cuda:
            self.model.model.embed_tokens = _on_cpu(self.model.model.embed_tokens, "cuda")
            self.model.lm_head = _on_cpu(self.model.lm_head, "cuda")
            self.model.model.layers.to("cuda")
            self.model.model.norm.to("cuda")
        elif "device_map" not in mkw:
            self.model.to(self.device)
        self.model.eval()
        self.load_seconds = round(time.time() - t0, 1)
        self._torch = torch
        import threading
        self._tok_lock = threading.Lock()   # fast tokenizers fail if two threads use one at once (worker /count)

    def _format(self, prompt: str, system: str | None) -> str:
        return format_ayurparam(prompt, system)

    def count_tokens(self, prompt: str, system: str | None = None) -> int:
        with self._tok_lock:
            return len(self.tok(self._format(prompt, system))["input_ids"])

    @property
    def exact_tokens(self) -> bool:
        return True

    # tokens that end AyurParam's turn. The tokenizer's eos is </actual_response>, but the model's
    # generation_config ends on </s>, and <user> / <context> start a new (invented) turn. These are special tokens,
    # so decode(skip_special_tokens=True) deletes them and clean_reply() could never cut the reply there.
    STOP_TOKENS = ("</actual_response>", "</s>", "<user>", "<context>")

    def _stop_ids(self) -> set[int]:
        if getattr(self, "_stops", None) is None:
            ids = set()
            eos = getattr(self.tok, "eos_token_id", None)
            gen_eos = getattr(getattr(self.model, "generation_config", None), "eos_token_id", None)
            for x in [eos] + (list(gen_eos) if isinstance(gen_eos, (list, tuple)) else [gen_eos]):
                if isinstance(x, int):
                    ids.add(x)
            conv, unk = getattr(self.tok, "convert_tokens_to_ids", None), getattr(self.tok, "unk_token_id", None)
            for t in self.STOP_TOKENS if conv else ():
                i = conv(t)
                if isinstance(i, int) and i != unk:
                    ids.add(i)
            self._stops = ids
        return self._stops

    def _is_oom(self, e: BaseException) -> bool:
        oom = getattr(getattr(self._torch, "cuda", None), "OutOfMemoryError", None)
        return (oom is not None and isinstance(e, oom)) or "out of memory" in str(e).lower()

    def generate(self, prompt: str, max_new_tokens: int | None = None, system: str | None = None) -> str:
        text = self._format(prompt, system)
        with self._tok_lock:
            inputs = self.tok(text, return_tensors="pt").to(self.model.device)
        max_new = max_new_tokens or self.s.max_new_tokens
        inputs, max_new = self._fit_context(inputs, max_new)
        stops = self._stop_ids()
        kw = dict(max_new_tokens=max_new, do_sample=False, repetition_penalty=1.1,
                  eos_token_id=sorted(stops) or self.tok.eos_token_id,
                  pad_token_id=self.tok.pad_token_id if self.tok.pad_token_id is not None else self.tok.eos_token_id)
        with self._torch.no_grad():
            out = None
            if getattr(self, "_lean_cache_ok", True):
                try:
                    out = self._greedy_cached(inputs["input_ids"], max_new, kw["repetition_penalty"])
                except Exception as e:  # noqa: BLE001 - another transformers version: use generate() below
                    if self.device == "cuda":
                        self._torch.cuda.empty_cache()
                    if self._is_oom(e):
                        # out of GPU memory (a long prompt): generate() needs MORE memory, so do not switch to it
                        # for good; this answer fails (the app shows the sources) and the next one tries again
                        raise
                    log.warning("lean cached decoding failed (%r); falling back to generate()", e)
                    self._lean_cache_ok = False
            if out is None and getattr(self, "_cache_ok", True):
                try:
                    out = self.model.generate(**inputs, **kw)
                except (TypeError, AttributeError):
                    # AyurParam's own code breaks with the KV cache on transformers 4.57 (HPC, 3 Dec 2026)
                    log.warning("generate() with the KV cache failed; using the lean no-cache loop from now on")
                    self._cache_ok = False
            if out is None:
                out = self._greedy_no_cache(inputs["input_ids"], max_new, kw["repetition_penalty"])
        new = out[0][inputs["input_ids"].shape[1]:].tolist()
        for i, t in enumerate(new):   # everything after the end of the turn is dropped
            if t in stops:
                new = new[:i]
                break
        with self._tok_lock:
            reply = self.tok.decode(new, skip_special_tokens=True)
        return clean_reply(reply)

    def _greedy_cached(self, ids, max_new: int, penalty: float):
        """Greedy decoding WITH the KV cache, computing the vocabulary logits for the last position only.
        generate() makes float32 logits for every prompt position on the first step (256k vocabulary x 1,000 tokens
        = 1 GB), which does not fit a 6 GB laptop GPU next to the 4-bit model. Same output as generate() with
        do_sample=False and the same repetition penalty. Works with AyurParam's tuple cache (transformers 4.53.1;
        tested on an RTX 3050 6 GB, 10 Dec 2026)."""
        torch = self._torch
        body = getattr(self.model, "model", None)
        head = getattr(self.model, "lm_head", None)
        if body is None or head is None:
            raise RuntimeError("unexpected model layout")
        stops = self._stop_ids()
        out = body(input_ids=ids, use_cache=True, return_dict=True)
        past, hidden = out.past_key_values, out.last_hidden_state[:, -1, :]
        if past is None:
            raise RuntimeError("model returned no cache")
        ids = ids.to(hidden.device)   # the embedding may sit on the CPU (PRAMANA_VOCAB_ON_CPU) while the rest is on the GPU
        for step in range(max_new):
            logits = head(hidden).float()
            seen = logits.gather(1, ids)
            logits.scatter_(1, ids, torch.where(seen < 0, seen * penalty, seen / penalty))
            nxt = logits.argmax(dim=-1, keepdim=True)
            ids = torch.cat([ids, nxt], dim=1)
            if int(nxt) in stops or step == max_new - 1:   # no forward pass for a token that is never used
                break
            out = body(input_ids=nxt, past_key_values=past, use_cache=True, return_dict=True)
            past, hidden = out.past_key_values, out.last_hidden_state[:, -1, :]
        return ids

    def _greedy_no_cache(self, ids, max_new: int, penalty: float):
        """Greedy decoding without the KV cache, as generate(use_cache=False) would do, but computing the
        vocabulary logits for the LAST position only. generate() builds fp32 logits for every position at every
        step (256k vocabulary x ~1,300 tokens = 1.3 GB+), which ran the shared 20 GB MIG slice out of memory."""
        torch = self._torch
        body = getattr(self.model, "model", None)
        head = getattr(self.model, "lm_head", None)
        if body is None or head is None:   # not the expected layout: fall back to transformers
            return self.model.generate(input_ids=ids, max_new_tokens=max_new, do_sample=False, use_cache=False,
                                       repetition_penalty=penalty, eos_token_id=sorted(self._stop_ids()) or None,
                                       pad_token_id=self.tok.eos_token_id)
        stops = self._stop_ids()
        for _ in range(max_new):
            hidden = body(input_ids=ids, use_cache=False)[0][:, -1, :]
            logits = head(hidden).float()
            ids = ids.to(logits.device)
            seen = logits.gather(1, ids)                                   # repetition penalty, as transformers
            logits.scatter_(1, ids, torch.where(seen < 0, seen * penalty, seen / penalty))
            nxt = logits.argmax(dim=-1, keepdim=True)
            ids = torch.cat([ids, nxt], dim=1)
            if int(nxt) in stops:
                break
        return ids

    def _fit_context(self, inputs, max_new: int, min_new: int = 32):
        """Last guard: prompt + answer must fit AyurParam's context. Callers trim evidence first (prompts.py), so
        this only fires for unexpected inputs. Shrinks the answer length, then keeps the END of the prompt (the
        question and the <assistant> tag) if the prompt alone is still too long. Never fails silently: logs it."""
        ctx = self.s.context_tokens
        n = inputs["input_ids"].shape[1]
        if n + max_new <= ctx:
            return inputs, max_new
        if ctx - n >= min_new:
            print(f"[llm] prompt {n} tokens: answer limited to {ctx - n} new tokens (context {ctx})", flush=True)
            return inputs, ctx - n
        keep = ctx - min_new
        print(f"[llm] WARNING prompt {n} tokens > context {ctx}: kept the last {keep} tokens", flush=True)
        return {k: v[:, -keep:] for k, v in inputs.items()}, min_new

    def info(self) -> dict:
        rev = self.s.model_revision
        if self.s.model_path:   # weights from a folder: report what hpc/setup.sh actually downloaded, not .env
            f = Path(self.s.model_path) / "REVISION"
            rev = f.read_text().strip() if f.exists() else "unknown (local folder)"
        return {"backend": self.name, "model": self.s.model_path or self.s.model, "revision": rev,
                "vocab_on_cpu": self.s.vocab_on_cpu,
                "device": self.device, "4bit": self.s.load_4bit, "load_seconds": self.load_seconds,
                "context_tokens": self.s.context_tokens}


# --------------------------------------------------------------------------------------------- remote
class RemoteLLM(LLM):
    """Calls the worker (`python -m pramana.worker`) over HTTP: POST /generate {prompt, max_new_tokens, system}."""
    name = "remote"

    DOWN_SECONDS = 30      # after the worker could not be reached, fail at once for this long
    COUNT_TIMEOUT = 15     # /count only runs the tokenizer: a worker that takes longer is stuck
    _down_until = 0.0

    def __init__(self, s: Settings, timeout: int | None = None):
        if not s.remote_url:
            raise ValueError("PRAMANA_LLM=remote needs PRAMANA_REMOTE_URL (e.g. http://127.0.0.1:8765)")
        self.s, self.timeout = s, timeout or s.remote_timeout
        self._down_until = 0.0

    def _post(self, path: str, payload: dict | None, timeout: float | None = None) -> dict:
        """One HTTP call. When the worker cannot be reached or times out (tunnel closed, SLURM job ended), later
        calls fail at once for DOWN_SECONDS: one answer makes several calls (safety, token counts, one per passage),
        and each would otherwise wait the full timeout while the visitor watches a spinner."""
        if time.time() < self._down_until:
            raise ConnectionError(f"worker unreachable (retrying in {self._down_until - time.time():.0f}s)")
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(self.s.remote_url + path, data=data, method="POST" if data else "GET",
                                     headers={"Content-Type": "application/json"})
        if self.s.remote_token:
            req.add_header("Authorization", f"Bearer {self.s.remote_token}")
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError:
            raise   # the worker answered (401, 404, 500): it is up
        except (urllib.error.URLError, TimeoutError, OSError):
            self._down_until = time.time() + self.DOWN_SECONDS
            raise

    def generate(self, prompt: str, max_new_tokens: int | None = None, system: str | None = None) -> str:
        return self._post("/generate", {"prompt": prompt, "system": system,
                                        "max_new_tokens": max_new_tokens or self.s.max_new_tokens})["text"]

    _count_ok: bool | None = None   # None = not tried; False = worker has no /count (older version)

    def count_tokens(self, prompt: str, system: str | None = None) -> int:
        if self._count_ok is not False:
            try:
                n = int(self._post("/count", {"prompt": prompt, "system": system},
                                   timeout=min(self.timeout, self.COUNT_TIMEOUT))["tokens"])
                self._count_ok = True
                return n
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                self._count_ok = False
                print("[llm] worker has no /count endpoint; estimating prompt tokens", flush=True)
            except (urllib.error.URLError, TimeoutError, OSError) as e:   # worker unreachable: generate() will say so
                print(f"[llm] worker /count failed ({e}); estimating prompt tokens", flush=True)
        return super().count_tokens(prompt, system)

    @property
    def exact_tokens(self) -> bool:
        return bool(self._count_ok)

    def info(self) -> dict:
        try:
            return {"backend": self.name, "url": self.s.remote_url,
                    **self._post("/health", None, timeout=min(self.timeout, self.COUNT_TIMEOUT))}
        except Exception as e:  # noqa: BLE001 - shown in the app, never fatal
            return {"backend": self.name, "url": self.s.remote_url, "error": str(e)}


def make_llm(s: Settings) -> LLM:
    if s.llm == "mock":
        return MockLLM()
    if s.llm == "local":
        return LocalLLM(s)
    if s.llm == "remote":
        return RemoteLLM(s)
    raise ValueError(f"PRAMANA_LLM must be mock, local or remote, not {s.llm!r}")


@lru_cache(maxsize=4)
def _cached(backend: str) -> LLM:
    return make_llm(get_settings(llm=backend))


def get_llm(backend: str | None = None) -> LLM:
    """The shared model for this process (loaded once)."""
    return _cached(backend or get_settings().llm)
