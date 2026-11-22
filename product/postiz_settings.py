"""Local ClipFoundry connection to the bundled, independent Postiz service."""
import json
import os
import tempfile
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from model_settings import require_local_request

router = APIRouter(prefix="/api/product/postiz", tags=["Local Postiz connection"])


def settings_path():
    return Path(os.environ.get("PRODUCT_POSTIZ_SETTINGS", "output/.product/postiz.json"))


def settings():
    path = settings_path()
    if path.is_file() and not path.is_symlink():
        try:
            saved = json.loads(path.read_text())
            return {"api_key": str(saved.get("api_key") or "")}
        except (OSError, ValueError, TypeError):
            pass
    return {"api_key": ""}


def service_url():
    return os.environ.get("PRODUCT_POSTIZ_URL", "http://postiz:5000").rstrip("/")


class PostizCredentials(BaseModel):
    api_key: str | None = Field(default=None, max_length=8192)


@router.get("")
def get_settings(request: Request):
    require_local_request(request)
    return {"configured": bool(settings()["api_key"]), "has_api_key": bool(settings()["api_key"]),
            "url": "http://localhost:4007"}


@router.put("")
def put_settings(data: PostizCredentials, request: Request):
    require_local_request(request)
    api_key = (data.api_key if data.api_key is not None else settings()["api_key"]).strip()
    if not api_key or any(ord(char) < 32 for char in api_key):
        raise HTTPException(422, "Enter a valid Postiz API key.")
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix=".postiz-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as output:
            json.dump({"api_key": api_key}, output)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return {"configured": True, "has_api_key": True, "url": "http://localhost:4007"}


async def _get(path):
    key = settings()["api_key"]
    if not key:
        raise HTTPException(409, "Create a Postiz API key and save it first.")
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False, trust_env=False) as client:
            response = await client.get(service_url() + path, headers={"Authorization": key})
    except httpx.HTTPError as error:
        raise HTTPException(502, "Could not reach the local Postiz service.") from error
    if response.status_code in (401, 403):
        raise HTTPException(401, "Postiz rejected this API key. Check or recreate it in Postiz settings.")
    if response.status_code != 200:
        raise HTTPException(502, f"Postiz request failed (HTTP {response.status_code}).")
    try:
        return response.json()
    except ValueError as error:
        raise HTTPException(502, "Postiz returned an unreadable response.") from error


@router.get("/check")
async def check(request: Request):
    require_local_request(request)
    data = await _get("/api/public/v1/me")
    organization = data.get("organization") or {}
    return {"connected": True, "organization": str(organization.get("name") or "")[:200]}


@router.get("/integrations")
async def integrations(request: Request):
    require_local_request(request)
    data = await _get("/api/public/v1/integrations")
    if not isinstance(data, list):
        raise HTTPException(502, "Postiz returned an unexpected channel list.")
    result = []
    for item in data[:100]:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        result.append({"id": str(item["id"])[:256], "name": str(item.get("name") or "")[:256],
                       "platform": str(item.get("identifier") or "")[:80],
                       "disabled": bool(item.get("disabled"))})
    return {"integrations": result}
