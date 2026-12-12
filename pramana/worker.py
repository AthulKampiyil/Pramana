"""AyurParam over HTTP, for a GPU machine (college HPC node or Colab). Standard library only.

    PRAMANA_LLM=local python -m pramana.worker --port 8765
    # on your laptop / the app:  PRAMANA_LLM=remote  PRAMANA_REMOTE_URL=http://127.0.0.1:8765

Endpoints:  GET /health -> model info     POST /generate {prompt, system?, max_new_tokens?} -> {text, seconds}
            POST /count {prompt, system?} -> {tokens}   (AyurParam's tokenizer, for the 2,048-token budget)
Set PRAMANA_REMOTE_TOKEN on both sides to require "Authorization: Bearer <token>".
It listens on 127.0.0.1 by default: reach it through an SSH tunnel (hpc/README.md), never expose it openly.
"""
from __future__ import annotations

import argparse
import hmac
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .config import get_settings
from .llm import LLM, make_llm

MAX_PROMPT_CHARS = 60_000
QUEUE_SECONDS = 120   # a request that waited this long for the GPU gets 503: its caller has likely given up already


def make_server(llm: LLM, host: str, port: int, token: str = "") -> ThreadingHTTPServer:
    lock = threading.Lock()   # one generation at a time on the GPU

    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: dict):
            data = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _authorised(self) -> bool:
            given = self.headers.get("Authorization", "").encode()
            return not token or hmac.compare_digest(given, f"Bearer {token}".encode())

        def do_GET(self):  # noqa: N802
            if self.path != "/health":
                return self._send(404, {"error": "not found"})
            if not self._authorised():
                return self._send(401, {"error": "unauthorised"})
            self._send(200, {"ok": True, **llm.info()})

        def do_POST(self):  # noqa: N802
            if self.path not in ("/generate", "/count"):
                return self._send(404, {"error": "not found"})
            if not self._authorised():
                return self._send(401, {"error": "unauthorised"})
            try:
                n = int(self.headers.get("Content-Length", 0))
                if not 0 < n <= 4 * MAX_PROMPT_CHARS + 4096:
                    raise ValueError("body missing or too large")
                req = json.loads(self.rfile.read(n).decode())
                if not isinstance(req, dict):
                    raise ValueError("body must be a JSON object")
                prompt = str(req["prompt"])[:MAX_PROMPT_CHARS]
                max_new = max(1, min(int(req.get("max_new_tokens") or 400), 1024))
                system = req.get("system")
                system = str(system) if system is not None else None
            except (ValueError, KeyError, TypeError, UnicodeDecodeError, OverflowError) as e:   # 1e999 tokens
                return self._send(400, {"error": f"bad request: {e}"})
            if self.path == "/count":   # tokenizer only: does not wait for a running generation
                try:
                    return self._send(200, {"tokens": llm.count_tokens(prompt, system=system)})
                except Exception as e:  # noqa: BLE001
                    return self._send(500, {"error": f"count failed: {type(e).__name__}"})
            t0 = time.time()
            if not lock.acquire(timeout=QUEUE_SECONDS):
                return self._send(503, {"error": "busy"})
            try:
                text = llm.generate(prompt, max_new_tokens=max_new, system=system)
            except Exception as e:  # noqa: BLE001 - e.g. CUDA out of memory: tell the caller, keep serving
                print(f"[worker] generate failed: {e!r}", flush=True)
                return self._send(500, {"error": f"generation failed: {type(e).__name__}"})
            finally:
                lock.release()
            self._send(200, {"text": text, "seconds": round(time.time() - t0, 2)})

        def log_message(self, fmt, *args):  # quieter logs
            print(f"[worker] {self.address_string()} {fmt % args}", flush=True)

    return ThreadingHTTPServer((host, port), Handler)


def main():
    s = get_settings()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default=s.worker_host)
    ap.add_argument("--port", type=int, default=s.worker_port)
    ap.add_argument("--backend", default=s.llm if s.llm != "remote" else "local", choices=["local", "mock"])
    args = ap.parse_args()
    s.llm = args.backend
    print(f"loading {args.backend} backend …", flush=True)
    llm = make_llm(s)
    print("ready:", llm.info(), flush=True)
    srv = make_server(llm, args.host, args.port, s.remote_token)
    print(f"listening on http://{args.host}:{args.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
