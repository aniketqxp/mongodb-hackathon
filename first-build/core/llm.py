"""One small LLM client: Groq first, then a fallback provider, with automatic failover on errors,
timeouts and rate limits. Structured output (JSON schema), temperature 0. Logs which provider served
each call (never keys or prompts) to .cache/llm_calls.jsonl."""
import json
import os
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values

_LOG = Path(__file__).resolve().parent.parent / ".cache" / "llm_calls.jsonl"


def _key(name, extra_file_var="GOVMEM_EXTRA_ENV"):
    if os.environ.get(name):
        return os.environ[name]
    f = os.environ.get(extra_file_var)
    if f and Path(f).exists():  # read ONE named key from an extra env file; nothing else is loaded
        return dotenv_values(f).get(name)
    return None


def providers():
    out = []
    if _key("GROQ_API_KEY"):
        out.append({"name": "groq", "url": "https://api.groq.com/openai/v1/chat/completions",
                    "key": "GROQ_API_KEY", "model": os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")})
    if _key("OPENROUTER_API_KEY"):
        out.append({"name": "openrouter", "url": "https://openrouter.ai/api/v1/chat/completions",
                    "key": "OPENROUTER_API_KEY", "model": os.environ.get("OPENROUTER_MODEL", "openai/gpt-4.1-mini")})
    if _key("OPENAI_API_KEY"):
        out.append({"name": "openai", "url": "https://api.openai.com/v1/chat/completions",
                    "key": "OPENAI_API_KEY", "model": os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")})
    return out


class LLMError(RuntimeError):
    pass


def complete_json(system, user, schema, name="out", purpose="", timeout=20):
    """Return (parsed_json, provider_name). Tries providers in order; fails over on any error."""
    errors = []
    for p in providers():
        t0 = time.time()
        try:
            r = httpx.post(p["url"], timeout=timeout, headers={"Authorization": f"Bearer {_key(p['key'])}"}, json={
                "model": p["model"], "temperature": 0,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": name, "strict": True, "schema": schema}}})
            if r.status_code == 429 or r.status_code >= 500:
                raise LLMError(f"{p['name']} http {r.status_code}")
            r.raise_for_status()
            body = r.json()
            out = json.loads(body["choices"][0]["message"]["content"])
            _log(p, purpose, "ok", time.time() - t0, body.get("usage", {}))
            return out, p["name"]
        except Exception as e:  # noqa: BLE001 - failover on anything (timeouts, 4xx schema refusals, parse errors)
            _log(p, purpose, f"fail: {type(e).__name__}", time.time() - t0, {})
            errors.append(f"{p['name']}: {type(e).__name__}")
    raise LLMError("all providers failed: " + "; ".join(errors) if errors else "no LLM provider configured")


def _log(p, purpose, status, secs, usage):
    _LOG.parent.mkdir(exist_ok=True)
    with _LOG.open("a") as f:
        f.write(json.dumps({"ts": time.time(), "provider": p["name"], "model": p["model"], "purpose": purpose,
                            "status": status, "secs": round(secs, 2), "usage": usage}) + "\n")
