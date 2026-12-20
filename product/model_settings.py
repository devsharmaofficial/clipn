"""Independent model preferences for the single-user, localhost product.

Mount ``router`` on the app and call ``initialize()`` before accepting jobs.
Job launchers must snapshot os.environ (the existing child_env() does this).
"""
from __future__ import annotations

import ipaddress
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
import jwt

router = APIRouter(prefix="/api/product/model", tags=["Model settings"])
_lock = threading.RLock()
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
LOCAL_BROWSER_HOSTS = {"localhost", "127.0.0.1", "::1"}
BROWSER_HOSTS = set(LOCAL_BROWSER_HOSTS)
# The local product may also be fronted by a trusted public origin (the Vercel
# dashboard rewrites /api/* to the single-user backend). Keep the browser-host
# check aligned with that origin instead of hard-coding loopback only.
TRUSTED_ORIGINS = {
    origin.strip().rstrip("/") for origin in os.environ.get(
        "PRODUCT_TRUSTED_ORIGINS",
        "http://localhost:5176,http://127.0.0.1:5176,http://localhost:8001,http://127.0.0.1:8001,"
        "https://clipn.vercel.app",
    ).split(",") if origin.strip()
}
for _origin in TRUSTED_ORIGINS:
    try:
        _host = urlsplit(_origin).hostname
    except ValueError:
        _host = None
    if _host:
        BROWSER_HOSTS.add(_host)
# Vercel rewrites to the backend's public IP, so FastAPI sees that host even
# though the browser only ever talks to the trusted dashboard origin. Keep
# proxy hosts separate: an unauthenticated direct caller cannot use the public
# IP as a substitute for a trusted browser origin.
PROXY_HOSTS = {
    host.strip() for host in os.environ.get("PRODUCT_TRUSTED_HOSTS", "").split(",")
    if host.strip()
}
AZURE_CLIENT_ID = os.environ.get("CLIPN_AZURE_CLIENT_ID", "4b9a8ea2-cc74-4493-bc25-11060e5bc4b5")
AZURE_TENANT_ID = os.environ.get("CLIPN_AZURE_TENANT_ID", "8549f92e-689f-4e8d-8599-c1a64ef69f78")
AZURE_ADMIN_OBJECT_ID = os.environ.get("CLIPN_AZURE_ADMIN_OBJECT_ID", "cb703ce3-37fa-4822-811a-8b161b6e32c4")
_jwks_client = None
_jwks_at = 0.0

def _is_admin_token(request: Request) -> bool:
    global _jwks_client, _jwks_at
    value = request.headers.get("authorization", "")
    if not value.lower().startswith("bearer "):
        return False
    try:
        if _jwks_client is None or time.time() - _jwks_at > 3600:
            _jwks_client = jwt.PyJWKClient(f"https://login.microsoftonline.com/{AZURE_TENANT_ID}/discovery/v2.0/keys")
            _jwks_at = time.time()
        signing_key = _jwks_client.get_signing_key_from_jwt(value[7:]).key
        claims = jwt.decode(value[7:], signing_key, algorithms=["RS256"], audience=AZURE_CLIENT_ID, issuer=f"https://login.microsoftonline.com/{AZURE_TENANT_ID}/v2.0")
        return claims.get("oid") == AZURE_ADMIN_OBJECT_ID
    except Exception:
        return False


class Preferences(BaseModel):
    mode: str = "local"
    base_url: str = "http://host.docker.internal:11434/v1"
    model: str = Field(default="gemma3:4b", min_length=1, max_length=200)
    api_key: str | None = Field(default=None, max_length=8192)


def settings_path() -> Path:
    return Path(os.environ.get("PRODUCT_MODEL_SETTINGS", "output/.product/model.json"))


def validate(prefs: Preferences) -> Preferences:
    prefs = prefs.model_copy(update={"base_url": prefs.base_url.strip().rstrip("/"),
                                     "model": prefs.model.strip()})
    if prefs.mode not in {"local", "byok", "gemini"} or not prefs.model:
        raise HTTPException(422, "Choose Local Gemma, Gemini API, or a compatible BYOK model.")
    try:
        url = urlsplit(prefs.base_url)
        _ = url.port
    except ValueError:
        raise HTTPException(422, "Invalid model endpoint.")
    if (not url.hostname or url.username or url.password or url.query or url.fragment
            or any(ord(c) < 32 for c in prefs.base_url + prefs.model)):
        raise HTTPException(422, "Use an endpoint without credentials, query parameters or fragments.")
    if prefs.mode in {"local", "gemini"}:
        if prefs.mode == "gemini":
            if url.scheme != "https" or url.hostname != "generativelanguage.googleapis.com":
                raise HTTPException(422, "Gemini API mode must use generativelanguage.googleapis.com over HTTPS.")
            return prefs
        if url.scheme not in {"http", "https"} or url.hostname not in LOCAL_HOSTS:
            raise HTTPException(422, "Local mode requires localhost or host.docker.internal.")
        prefs.api_key = ""
    else:
        if url.scheme != "https" or url.hostname in LOCAL_HOSTS:
            raise HTTPException(422, "BYOK requires a public HTTPS endpoint.")
        try:
            address = ipaddress.ip_address(url.hostname)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            raise HTTPException(422, "BYOK requires a public HTTPS endpoint.")
        if url.hostname.endswith((".local", ".internal", ".localhost")):
            raise HTTPException(422, "BYOK requires a public HTTPS endpoint.")
    return prefs


def read_preferences() -> Preferences:
    path = settings_path()
    if path.exists():
        return validate(Preferences.model_validate_json(path.read_text()))
    return Preferences()


def public_preferences(prefs: Preferences) -> dict:
    return {"mode": prefs.mode, "base_url": prefs.base_url, "model": prefs.model,
            "has_api_key": bool(prefs.api_key), "scope": "new_jobs",
            "api_fees": "none" if prefs.mode == "local" else "provider_billed"}


def apply_preferences(prefs: Preferences) -> None:
    if prefs.mode == "gemini":
        # Gemini uses its native SDK (including image/video inputs); don't route
        # it through the OpenAI-compatible local backend.
        os.environ.pop("LLM_PROVIDER", None)
        os.environ.pop("LLM_BASE_URL", None)
        os.environ.pop("LLM_MODEL", None)
        os.environ.pop("LLM_API_KEY", None)
        os.environ.update(GEMINI_API_KEY=prefs.api_key or "",
                          GEMINI_MODEL=prefs.model,
                          PRODUCT_MODEL_MODE="byok")
        return
    # Restore the existing container-level Gemini key if the user switches
    # back from Gemini to a local or OpenAI-compatible model.
    if os.environ.get("PRODUCT_MODEL_MODE") == "byok":
        container_key = os.environ.get("PRODUCT_CONTAINER_GEMINI_API_KEY")
        if container_key:
            os.environ["GEMINI_API_KEY"] = container_key
    os.environ.update(LLM_PROVIDER="openai", LLM_BASE_URL=prefs.base_url,
                      LLM_MODEL=prefs.model, LLM_API_KEY=prefs.api_key or "ollama",
                      PRODUCT_MODEL_MODE=prefs.mode)


def initialize() -> None:
    with _lock:
        if os.environ.get("GEMINI_API_KEY") and not os.environ.get("PRODUCT_CONTAINER_GEMINI_API_KEY"):
            os.environ["PRODUCT_CONTAINER_GEMINI_API_KEY"] = os.environ["GEMINI_API_KEY"]
        apply_preferences(read_preferences())


def ready_status(prefs: Preferences | None = None) -> dict:
    prefs = prefs or read_preferences()
    if prefs.mode == "gemini":
        return {"reachable": bool(prefs.api_key), "model_available": bool(prefs.api_key),
                "message": "Gemini API key is saved. Provider availability is checked when a job runs."}
    return check_endpoint(prefs)


def require_local_request(request: Request) -> None:
    if _is_admin_token(request):
        return
    # Host validation also rejects DNS rebinding. Missing Origin is permitted
    # for local CLI clients; browser cross-site writes are rejected.
    origin = request.headers.get("origin")
    trusted_origin = False
    if origin:
        try:
            parsed = urlsplit(origin)
            normalized_origin = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
        except ValueError:
            raise HTTPException(403, "Cross-site settings changes are not allowed.")
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in BROWSER_HOSTS or normalized_origin not in TRUSTED_ORIGINS:
            raise HTTPException(403, "Cross-site settings changes are not allowed.")
        trusted_origin = True
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Cross-site settings changes are not allowed.")
    if request.url.hostname in LOCAL_BROWSER_HOSTS:
        return
    if request.url.hostname in BROWSER_HOSTS:
        # A trusted dashboard host can read redacted settings and check status
        # without an Origin header, but writes still need that header.
        if request.method in {"GET", "HEAD", "OPTIONS"} or trusted_origin:
            return
    if request.url.hostname in PROXY_HOSTS:
        if request.method in {"GET", "HEAD", "OPTIONS"} or trusted_origin:
            return
        # The model-readiness check is a read-only POST and Vercel may not send
        # an Origin for same-origin fetches.
        if request.method == "POST" and request.url.path == "/api/product/model/check":
            return
    raise HTTPException(403, "Model settings are unavailable for this host.")


@router.get("")
def get_model(request: Request):
    require_local_request(request)
    with _lock:
        return public_preferences(read_preferences())


@router.put("")
def put_model(prefs: Preferences, request: Request):
    require_local_request(request)
    with _lock:
        prefs = validate(prefs)
        previous = read_preferences()
        # Omitting a key preserves it only for the same provider endpoint.
        if prefs.api_key is None:
            prefs.api_key = previous.api_key if (prefs.mode == previous.mode
                and prefs.base_url == previous.base_url) else ""
        if prefs.mode == "gemini" and not (prefs.api_key or "").strip():
            raise HTTPException(422, "Enter your Gemini AI Studio API key.")
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, temporary = tempfile.mkstemp(prefix=".model-", dir=path.parent)
        try:
            with os.fdopen(fd, "w") as handle:
                json.dump(prefs.model_dump(), handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        apply_preferences(prefs)
        return public_preferences(prefs)


def check_endpoint(prefs: Preferences) -> dict:
    if prefs.mode == "gemini":
        if not (prefs.api_key or "").strip():
            return {"reachable": False, "model_available": False,
                    "inference_verified": False,
                    "message": "Save a Gemini AI Studio API key first."}
        # This check deliberately avoids a generation call: a saved key is
        # enough to enable the UI, while model/quota availability is reported
        # with the provider's actual error when the user starts a job.
        return {"reachable": True, "model_available": True,
                "inference_verified": False,
                "message": "Gemini API key is saved. Provider availability is checked when a job runs."}
    host = urlsplit(prefs.base_url).hostname
    if prefs.mode == "byok":
        try:
            addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            if any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
                return {"reachable": False, "model_available": False,
                        "message": "The provider must resolve to a public address."}
        except OSError:
            return {"reachable": False, "model_available": False,
                    "message": "Could not resolve the provider hostname."}
    # Model listing performs no generation and incurs no inference request.
    try:
        with httpx.Client(timeout=10, follow_redirects=False, trust_env=False) as client:
            response = client.get(prefs.base_url + "/models", headers={
                "Authorization": "Bearer " + (prefs.api_key or "ollama")})
            if response.status_code != 200:
                return {"reachable": False, "model_available": False,
                        "message": f"Model listing returned HTTP {response.status_code}. Check the endpoint and key."}
            identifiers = {item.get("id") for item in response.json().get("data", [])
                           if isinstance(item, dict)}
            available = prefs.model in identifiers
            return {"reachable": True, "model_available": available,
                    "inference_verified": False,
                    "message": "Model is listed. Inference quality has not been tested." if available
                    else "Endpoint responded, but this model was not listed. Check the model name or download it."}
    except (httpx.HTTPError, ValueError, TypeError):
        return {"reachable": False, "model_available": False,
                "message": "Could not read the model list. Start the model server or check its endpoint."}


@router.post("/check")
def check_model(request: Request):
    require_local_request(request)
    with _lock:
        prefs = read_preferences()
    return ready_status(prefs)
