"""OpenAI-compatible text and image model backend.

Ollama, LM Studio, vLLM, llama.cpp's server, LocalAI and OpenRouter all speak
``POST {base}/chat/completions``. When ``LLM_BASE_URL`` is set (or
``LLM_PROVIDER=openai``), transcript scoring, detail passes, and text-only AI
edit suggestions can use this backend instead of Gemini.

Image-capable compatible models can also analyze sampled frames for silent
video. The layout picker (``layout_picker.py``), on-screen content detector
(``screencast_layout.py``), and screen-hook grounding
(``hook_grounding.py``) send sampled images to multimodal compatible models.

Structured output: the prompts already spell out the exact JSON shape, so a
plain ``json_object`` mode is enough for most models. The request first asks
for ``json_schema`` (Ollama, vLLM, llama.cpp and LM Studio enforce it); a
server that rejects that field gets the same request again with
``json_object``, then with no ``response_format`` at all. Whatever comes back
is validated with the same pydantic model Gemini's ``response_schema`` uses,
so ``main.py`` sees one shape regardless of provider.
"""
from __future__ import annotations

import json
import os
from typing import Optional, Tuple, Type

import httpx
from pydantic import BaseModel

DEFAULT_MODEL = "llama3.1:8b"
DEFAULT_TIMEOUT = 600.0  # local models on CPU are slow; a scoring batch can take minutes
# Ollama starts with a 4096-token context unless its server is explicitly
# configured otherwise. Keep requests inside that safe default; callers can
# raise this only when they have also raised OLLAMA_CONTEXT_LENGTH.
DEFAULT_CONTEXT = 4096
DEFAULT_MAX_TOKENS = 768


def provider() -> str:
    """``"openai"`` when a compatible endpoint is configured, else ``"gemini"``."""
    explicit = (os.environ.get("LLM_PROVIDER") or "").strip().lower()
    if explicit in ("openai", "ollama", "local", "openai-compatible"):
        return "openai"
    if explicit == "gemini":
        return "gemini"
    return "openai" if base_url() else "gemini"


def base_url() -> str:
    return (os.environ.get("LLM_BASE_URL") or "").strip().rstrip("/")


def model_name() -> str:
    return (os.environ.get("LLM_MODEL") or "").strip() or DEFAULT_MODEL


def active() -> bool:
    """True when the moment picker should call the OpenAI-compatible server."""
    return provider() == "openai" and bool(base_url())


def describe() -> Optional[dict]:
    """What ``/api/config`` tells the dashboard, or ``None`` when inactive."""
    if not active():
        return None
    return {"provider": "openai", "model": model_name(), "baseUrl": base_url()}


def _timeout() -> float:
    try:
        return float(os.environ.get("LLM_TIMEOUT") or DEFAULT_TIMEOUT)
    except ValueError:
        return DEFAULT_TIMEOUT


def _int_setting(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        return max(minimum, min(maximum, int(os.environ.get(name) or default)))
    except (TypeError, ValueError):
        return default


def _headers() -> dict:
    # Ollama ignores the key but the OpenAI client convention (and vLLM with
    # --api-key) wants the header present; "ollama" is the documented placeholder.
    key = (os.environ.get("LLM_API_KEY") or "ollama").strip()
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def _client(**kwargs) -> httpx.Client:
    """Factory so tests can swap in ``httpx.MockTransport``."""
    return httpx.Client(timeout=_timeout(), **kwargs)


def _response_formats(schema: Type[BaseModel]):
    name = getattr(schema, "__name__", "response").lower()
    yield {"type": "json_schema",
           "json_schema": {"name": name, "schema": schema.model_json_schema()}}
    yield {"type": "json_object"}
    yield None


def _is_format_rejection(resp: httpx.Response) -> bool:
    if resp.status_code not in (400, 422):
        return False
    body = resp.text.lower()
    return "response_format" in body or "json_schema" in body or "json_object" in body \
        or "format" in body


def _is_context_rejection(resp: httpx.Response) -> bool:
    """Whether the endpoint rejected a request before generation for context."""
    if resp.status_code not in (400, 413, 422):
        return False
    body = resp.text.lower()
    return any(phrase in body for phrase in (
        "prompt is longer than the context", "context length",
        "context window", "number of tokens", "input is too long",
        "maximum context length",
    ))


def generate_json(prompt: str, schema: Type[BaseModel], model: Optional[str] = None,
                  images: Optional[list[str]] = None,
                  ) -> Tuple[dict, Optional[dict]]:
    """One chat completion that must come back as JSON matching ``schema``.

    Returns ``(parsed_dict, cost_analysis)`` in the exact shape
    ``main._run_gemini_stage`` returns, so the caller does not branch on the
    provider. Raises on HTTP errors, empty bodies and schema violations; the
    retry policy lives in the caller, same as for Gemini.
    """
    import gemini_worker  # local import: keeps this module free of the google SDK

    url = f"{base_url()}/chat/completions"
    model = model or model_name()
    content = [{"type": "text", "text": prompt}]
    content.extend({"type": "image_url", "image_url": {"url": image}}
                   for image in (images or []))
    messages = [
        {"role": "system", "content": "You answer with a single JSON object and nothing else."},
        {"role": "user", "content": content if images else prompt},
    ]
    last_rejection: Optional[str] = None
    with _client() as client:
        for fmt in _response_formats(schema):
            # Ollama applies these through its OpenAI-compatible endpoint.
            # Keeping the model warm matters on a laptop: otherwise each
            # scoring/detail request can pay model load time again. The larger
            # context lets one Gemma call rank more windows without truncation;
            # the output cap is generous for the requested JSON schemas.
            body = {
                "model": model,
                "messages": messages,
                "temperature": 0.2,
                "stream": False,
                "max_tokens": _int_setting("LLM_MAX_TOKENS", DEFAULT_MAX_TOKENS, 512, 8192),
                "options": {
                    "num_ctx": _int_setting("LLM_CONTEXT_LENGTH", DEFAULT_CONTEXT, 4096, 131072),
                    "num_predict": _int_setting("LLM_MAX_TOKENS", DEFAULT_MAX_TOKENS, 512, 8192),
                    "keep_alive": os.environ.get("LLM_KEEP_ALIVE", "10m"),
                },
            }
            if fmt is not None:
                body["response_format"] = fmt
            resp = client.post(url, json=body, headers=_headers())
            if fmt is not None and _is_format_rejection(resp):
                # The server does not know this response_format flavour; the
                # next loop iteration asks for a looser one.
                last_rejection = resp.text[:200]
                continue
            if _is_context_rejection(resp):
                raise RuntimeError(
                    "LLM_CONTEXT_OVERFLOW: prompt exceeds the model's configured "
                    "context window; reduce the scoring batch or increase the "
                    "Ollama server context length."
                )
            if resp.status_code >= 400:
                raise RuntimeError(
                    f"LLM server {resp.status_code} from {url}: {resp.text[:300]}")
            data = resp.json()
            break
        else:
            raise RuntimeError(
                f"LLM server rejected every response_format variant: {last_rejection}")

    choices = data.get("choices") or []
    text = ""
    if choices:
        msg = choices[0].get("message") or {}
        text = msg.get("content") or ""
        if isinstance(text, list):  # some servers return content parts
            text = "".join(p.get("text", "") for p in text if isinstance(p, dict))
    parsed = gemini_worker._parse_json_response_text(text)
    # Validate against the same schema Gemini enforces server-side, so a
    # local model that drops a field fails here with a readable error
    # (retried by the caller) instead of deep inside the clip pipeline.
    validated = schema.model_validate(parsed).model_dump()

    usage = data.get("usage") or {}
    provider_mode = (os.environ.get("PRODUCT_MODEL_MODE") or "local").strip().lower()
    is_local = provider_mode != "byok"
    cost = {
        "input_tokens": int(usage.get("prompt_tokens") or 0),
        "output_tokens": int(usage.get("completion_tokens") or 0),
        "thinking_tokens": 0,
        "input_cost": 0.0 if is_local else None,
        "output_cost": 0.0 if is_local else None,
        "total_cost": 0.0 if is_local else None,
        "model": model,
        "price_estimated": False,
        "cost_known": is_local,
        "provider": "local" if is_local else "byok",
        "local": is_local,
    }
    return validated, cost
