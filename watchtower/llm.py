"""Watchtower's shared Responses API client. Credentials never enter source/logs."""
import os
import requests

DEFAULT_BASE_URL = "https://sub.pikaqiu.shop/v1"
DEFAULT_MODEL = "gpt-6.1-sol"


def generate(system, user, max_tokens=2600, timeout=180, api_key=None):
    key = api_key or os.environ.get("WATCHTOWER_API_KEY")
    if not key:
        return None
    base = os.environ.get("WATCHTOWER_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    model = os.environ.get("WATCHTOWER_MODEL", DEFAULT_MODEL)
    # No automatic retries or provider fallback: avoid unexpected extra charges.
    response = requests.post(
        base + "/responses",
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "x-openai-actor-authorization": "local-image-extension",
        },
        json={
            "model": model,
            "instructions": system,
            "input": user,
            "max_output_tokens": max_tokens,
            "store": False,
        },
        timeout=timeout,
    )
    # Do not log request exceptions: their URL or response could contain secrets.
    if not response.ok:
        raise RuntimeError(f"LLM HTTP {response.status_code}")
    data = response.json()
    if data.get("status") != "completed" or data.get("error"):
        raise RuntimeError("LLM did not complete (possibly output limit)")
    usage = data.get("usage") or {}
    print(f"[llm] model={model} input_tokens={usage.get('input_tokens', '?')} "
          f"output_tokens={usage.get('output_tokens', '?')}")
    # Read assistant output only, never reasoning or tool output.
    texts = [part.get("text", "")
             for item in data.get("output", []) if item.get("type") == "message"
             for part in item.get("content", []) if part.get("type") == "output_text"]
    text = "\n".join(texts).strip() or (data.get("output_text") or "").strip()
    if not text:
        raise RuntimeError("LLM returned no text")
    return text
