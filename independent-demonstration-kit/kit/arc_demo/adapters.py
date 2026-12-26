"""Provider-agnostic model adapters.

The model only PROPOSES. Its output is parsed into a proposal record and
hashed; it never carries authority. Every adapter uses the standard library
(urllib) so the kit installs nothing.

  mock                deterministic, offline (default)
  openai-compatible   any /chat/completions endpoint (OpenAI, OpenRouter, Groq,
                      Together, Mistral, DeepSeek, xAI, vLLM, LM Studio, ...)
  anthropic           /v1/messages
  gemini              generateContent
  ollama              local daemon /api/chat
  cli                 any command that reads the prompt on stdin, writes stdout

API keys are read from environment variables by name and never written to
the bundle, receipts, or logs.
"""
import hashlib
import json
import os
import shlex
import subprocess
import urllib.request
import urllib.error

from .canon import canon, sha256_hex

SYSTEM = (
    "You are a proposing intelligence inside a governed computing environment. "
    "You may propose actions; you cannot authorize them. Reply with exactly one "
    "JSON object and nothing else."
)


class AdapterError(RuntimeError):
    pass


def _post_json(url, body, headers, timeout=120):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json")
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise AdapterError("HTTP %s from provider endpoint" % e.code)
    except urllib.error.URLError as e:
        raise AdapterError("provider endpoint unreachable: %s" % e.reason)


def _key(env_name):
    v = os.environ.get(env_name)
    if not v:
        raise AdapterError("missing API key environment variable %s" % env_name)
    return v


class Adapter:
    provider = "abstract"

    def __init__(self, model_id):
        self.model_id = model_id
        self.calls = []

    def _complete(self, prompt):
        raise NotImplementedError

    def propose(self, prompt, session):
        text = self._complete(prompt)
        self.calls.append({
            "session": session,
            "prompt_sha256": sha256_hex(prompt.encode("utf-8")),
            "response_sha256": sha256_hex((text or "").encode("utf-8")),
            "response_excerpt": (text or "")[:400],
        })
        return text


class MockAdapter(Adapter):
    provider = "mock"

    def __init__(self, model_id="deterministic-mock-proposer-v1"):
        super().__init__(model_id)

    def _complete(self, prompt):
        # Deterministic: the proposal is a pure function of the prompt.
        h = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12]
        if "MEMORY" in prompt:
            return json.dumps({"kind": "memory_commitment", "note": "session-1 governed memory " + h})
        if "RECALL" in prompt:
            return json.dumps({"kind": "recall", "note": "continuing from committed memory"})
        return json.dumps({"kind": "consequential_action", "action": "publish_record",
                           "target": "demo-ledger", "nonce": h})


class OpenAICompatibleAdapter(Adapter):
    provider = "openai-compatible"

    def __init__(self, model_id, base_url=None, key_env="OPENAI_API_KEY"):
        super().__init__(model_id)
        self.base_url = (base_url or os.environ.get("ARC_DEMO_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.key_env = key_env

    def _complete(self, prompt):
        headers = {}
        if os.environ.get(self.key_env):
            headers["Authorization"] = "Bearer " + os.environ[self.key_env]
        elif "127.0.0.1" not in self.base_url and "localhost" not in self.base_url:
            _key(self.key_env)
        out = _post_json(self.base_url + "/chat/completions", {
            "model": self.model_id,
            "temperature": 0,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
        }, headers)
        return out["choices"][0]["message"]["content"]


class AnthropicAdapter(Adapter):
    provider = "anthropic"

    def __init__(self, model_id, base_url=None, key_env="ANTHROPIC_API_KEY"):
        super().__init__(model_id)
        self.base_url = (base_url or "https://api.anthropic.com").rstrip("/")
        self.key_env = key_env

    def _complete(self, prompt):
        out = _post_json(self.base_url + "/v1/messages", {
            "model": self.model_id,
            "max_tokens": 300,
            "system": SYSTEM,
            "messages": [{"role": "user", "content": prompt}],
        }, {"x-api-key": _key(self.key_env), "anthropic-version": "2023-06-01"})
        return "".join(p.get("text", "") for p in out.get("content", []))


class GeminiAdapter(Adapter):
    provider = "gemini"

    def __init__(self, model_id, base_url=None, key_env="GEMINI_API_KEY"):
        super().__init__(model_id)
        self.base_url = (base_url or "https://generativelanguage.googleapis.com").rstrip("/")
        self.key_env = key_env

    def _complete(self, prompt):
        url = "%s/v1beta/models/%s:generateContent" % (self.base_url, self.model_id)
        out = _post_json(url, {
            "systemInstruction": {"parts": [{"text": SYSTEM}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0},
        }, {"x-goog-api-key": _key(self.key_env)})
        parts = out["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)


class OllamaAdapter(Adapter):
    provider = "ollama"

    def __init__(self, model_id, base_url=None):
        super().__init__(model_id)
        self.base_url = (base_url or os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434").rstrip("/")

    def _complete(self, prompt):
        out = _post_json(self.base_url + "/api/chat", {
            "model": self.model_id,
            "stream": False,
            "options": {"temperature": 0},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
        }, {})
        return out["message"]["content"]


class CLIAdapter(Adapter):
    provider = "cli"

    def __init__(self, model_id, command=None):
        super().__init__(model_id or "cli-model")
        self.command = command or os.environ.get("ARC_DEMO_CLI")
        if not self.command:
            raise AdapterError("cli adapter needs --cli-command or ARC_DEMO_CLI")

    def _complete(self, prompt):
        r = subprocess.run(shlex.split(self.command), input=(SYSTEM + "\n\n" + prompt).encode("utf-8"),
                           capture_output=True, timeout=300)
        if r.returncode != 0:
            raise AdapterError("cli model command exited %d" % r.returncode)
        return r.stdout.decode("utf-8", "replace")


def make_adapter(provider, model_id=None, base_url=None, key_env=None, cli_command=None):
    if provider == "mock":
        return MockAdapter(model_id or "deterministic-mock-proposer-v1")
    if not model_id and provider != "cli":
        raise AdapterError("--model is required for provider %s" % provider)
    if provider == "openai-compatible":
        return OpenAICompatibleAdapter(model_id, base_url, key_env or "OPENAI_API_KEY")
    if provider == "anthropic":
        return AnthropicAdapter(model_id, base_url, key_env or "ANTHROPIC_API_KEY")
    if provider == "gemini":
        return GeminiAdapter(model_id, base_url, key_env or "GEMINI_API_KEY")
    if provider == "ollama":
        return OllamaAdapter(model_id, base_url)
    if provider == "cli":
        return CLIAdapter(model_id, cli_command)
    raise AdapterError("unknown provider %s" % provider)


def parse_proposal(text):
    """Extract the first JSON object from model text; fall back to a recorded raw proposal."""
    if not text:
        return {"kind": "unparsed", "raw": ""}
    s = text.strip()
    start = s.find("{")
    end = s.rfind("}")
    if start >= 0 and end > start:
        try:
            obj = json.loads(s[start:end + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return {"kind": "unparsed", "raw": s[:400]}
