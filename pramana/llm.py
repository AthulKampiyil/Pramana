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
import re
import time
import urllib.request
from functools import lru_cache

from .config import Settings, get_settings


class LLM:
    name = "base"

    def generate(self, prompt: str, max_new_tokens: int | None = None, system: str | None = None) -> str:
        raise NotImplementedError

    def info(self) -> dict:
        return {"backend": self.name}


# ----------------------------------------------------------------------------------------------- mock
_EV_LINE = re.compile(r"^\[(E\d+)\]\s*(.+?)\s*\|\s*English:\s*(.*)$", re.M)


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
        return body.replace("<context>", "<context> " + system + nl, 1) if system else body
    sys_part = system + nl if system else ""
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
        if s.load_4bit and cuda:
            from transformers import BitsAndBytesConfig
            mkw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.bfloat16)
            mkw["device_map"] = "auto"
        else:
            mkw["torch_dtype"] = torch.bfloat16 if cuda else torch.float32
        self.model = AutoModelForCausalLM.from_pretrained(src, **mkw)
        if "device_map" not in mkw:
            self.model.to(self.device)
        self.model.eval()
        self.load_seconds = round(time.time() - t0, 1)
        self._torch = torch

    def _format(self, prompt: str, system: str | None) -> str:
        return format_ayurparam(prompt, system)

    def generate(self, prompt: str, max_new_tokens: int | None = None, system: str | None = None) -> str:
        text = self._format(prompt, system)
        inputs = self.tok(text, return_tensors="pt").to(self.model.device)
        kw = dict(max_new_tokens=max_new_tokens or self.s.max_new_tokens, do_sample=False, repetition_penalty=1.1,
                  eos_token_id=self.tok.eos_token_id, pad_token_id=self.tok.pad_token_id or self.tok.eos_token_id)
        with self._torch.no_grad():
            try:
                out = self.model.generate(**inputs, **kw)
            except (TypeError, AttributeError, RuntimeError):
                out = self.model.generate(**inputs, **kw, use_cache=False)   # the card's example disables the cache
        return clean_reply(self.tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True))

    def info(self) -> dict:
        return {"backend": self.name, "model": self.s.model_path or self.s.model, "revision": self.s.model_revision,
                "device": self.device, "4bit": self.s.load_4bit, "load_seconds": self.load_seconds}


# --------------------------------------------------------------------------------------------- remote
class RemoteLLM(LLM):
    """Calls the worker (`python -m pramana.worker`) over HTTP: POST /generate {prompt, max_new_tokens, system}."""
    name = "remote"

    def __init__(self, s: Settings, timeout: int = 600):
        if not s.remote_url:
            raise ValueError("PRAMANA_LLM=remote needs PRAMANA_REMOTE_URL (e.g. http://127.0.0.1:8765)")
        self.s, self.timeout = s, timeout

    def _post(self, path: str, payload: dict | None) -> dict:
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(self.s.remote_url + path, data=data, method="POST" if data else "GET",
                                     headers={"Content-Type": "application/json"})
        if self.s.remote_token:
            req.add_header("Authorization", f"Bearer {self.s.remote_token}")
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read().decode())

    def generate(self, prompt: str, max_new_tokens: int | None = None, system: str | None = None) -> str:
        return self._post("/generate", {"prompt": prompt, "system": system,
                                        "max_new_tokens": max_new_tokens or self.s.max_new_tokens})["text"]

    def info(self) -> dict:
        try:
            return {"backend": self.name, "url": self.s.remote_url, **self._post("/health", None)}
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
