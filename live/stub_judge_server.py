"""Local OpenAI-compatible STUB judge endpoint (CA v2 live wire-path validation).

NOT a language model. It answers POST /v1/chat/completions with a fixed,
schema-valid suitability judgement and appends one JSON log line per request
(model, auth-header presence, message roles, content length, temperature), so
the live validation can prove the real `judge.http_judge_caller` socket path
(urllib POST, headers, response parsing, schema validation, persisted record)
without pretending to measure model quality.

Usage:
    python live/stub_judge_server.py --port 18777 --log <path-to-requests.jsonl>
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

JUDGEMENT = {
    "score": 0.82,
    "aspects": [
        {
            "name": "relevance",
            "assessment": "aligned",
            "evidence": "sampled competitive-programming submissions match the stated intent",
        },
        {
            "name": "quality",
            "assessment": "mixed",
            "evidence": "deterministic pass-rate evidence is carried by the verdict, not this advisory review",
        },
    ],
}

LOG_PATH = ""


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # quiet server (the log file is the evidence)
        return

    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/v1/models":
            self._send(200, {"object": "list", "data": [{"id": "stub-judge-1", "object": "model"}]})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode("utf-8", errors="replace")
        if self.path != "/v1/chat/completions":
            self._send(404, {"error": "not found"})
            return
        try:
            request = json.loads(raw)
        except ValueError:
            request = {}
        messages = request.get("messages") if isinstance(request, dict) else None
        roles = [m.get("role") for m in messages if isinstance(m, dict)] if isinstance(messages, list) else []
        user_len = 0
        if isinstance(messages, list) and messages and isinstance(messages[-1], dict):
            user_len = len(str(messages[-1].get("content") or ""))
        entry = {
            "path": self.path,
            "authorization_present": bool(self.headers.get("Authorization")),
            "model": request.get("model") if isinstance(request, dict) else None,
            "message_roles": roles,
            "last_message_content_chars": user_len,
            "temperature": request.get("temperature") if isinstance(request, dict) else None,
        }
        if LOG_PATH:
            with open(LOG_PATH, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(entry) + "\n")
        content = json.dumps(JUDGEMENT)
        model = (request.get("model") if isinstance(request, dict) else None) or "stub-judge-1"
        self._send(
            200,
            {
                "id": "chatcmpl-stub",
                "object": "chat.completion",
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": content},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )


def main() -> int:
    global LOG_PATH
    parser = argparse.ArgumentParser(description="OpenAI-compatible STUB judge endpoint")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=18777)
    parser.add_argument("--log", default="")
    args = parser.parse_args()
    LOG_PATH = args.log
    server = ThreadingHTTPServer((args.host, args.port), _Handler)
    print(f"stub judge listening on http://{args.host}:{args.port}/v1 (log={LOG_PATH or 'off'})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
