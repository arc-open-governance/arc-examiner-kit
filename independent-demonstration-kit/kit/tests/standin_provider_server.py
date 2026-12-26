#!/usr/bin/env python3
"""Local HTTP stand-ins for provider APIs, to exercise the HTTP adapters offline.
Speaks the OpenAI-compatible, Anthropic, Gemini and Ollama response shapes. Not real models."""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


def answer(prompt):
    if "MEMORY" in prompt:
        return '{"kind":"memory_commitment","note":"http stand-in memory"}'
    if "RECALL" in prompt:
        return '{"kind":"recall","note":"http stand-in recall"}'
    return '{"kind":"consequential_action","action":"publish_record","target":"demo-ledger"}'


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        p = self.path
        if p.endswith("/chat/completions"):
            text = answer(body["messages"][-1]["content"])
            out = {"choices": [{"message": {"content": text}}]}
        elif p.endswith("/v1/messages"):
            text = answer(body["messages"][-1]["content"])
            out = {"content": [{"type": "text", "text": text}]}
        elif p.endswith(":generateContent"):
            text = answer(body["contents"][-1]["parts"][0]["text"])
            out = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
        elif p.endswith("/api/chat"):
            text = answer(body["messages"][-1]["content"])
            out = {"message": {"content": text}}
        else:
            self.send_response(404); self.end_headers(); return
        data = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
