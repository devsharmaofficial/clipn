"""Local-only posting credentials for the optional Upload-Post adapter."""
import json
import os
import tempfile
import threading
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from model_settings import require_local_request

router = APIRouter(prefix="/api/product/social", tags=["Local social publishing"])
_lock = threading.RLock()


class Credentials(BaseModel):
    api_key: str | None = Field(default=None, max_length=8192)
    profile: str = Field(default="", max_length=256)


def settings_path():
    return Path(os.environ.get("PRODUCT_SOCIAL_SETTINGS", "output/.product/social.json"))


def credentials():
    path = settings_path()
    if path.is_file() and not path.is_symlink():
        try:
            data = json.loads(path.read_text())
            return {"api_key": str(data.get("api_key") or ""), "profile": str(data.get("profile") or "")}
        except (OSError, ValueError, TypeError):
            return {"api_key": "", "profile": ""}
    return {"api_key": os.getenv("UPLOAD_POST_API_KEY", ""),
            "profile": os.getenv("UPLOAD_POST_PROFILE", "")}


@router.get("")
def get_settings(request: Request):
    require_local_request(request)
    saved = credentials()
    return {"configured": bool(saved["api_key"] and saved["profile"]),
            "has_api_key": bool(saved["api_key"]), "profile": saved["profile"]}


@router.put("")
def put_settings(data: Credentials, request: Request):
    require_local_request(request)
    if request.method != "PUT":
        raise HTTPException(405)
    prior = credentials()
    api_key = (data.api_key if data.api_key is not None else prior["api_key"]).strip()
    profile = data.profile.strip() or prior["profile"]
    if not api_key or any(ord(c) < 32 for c in api_key + profile):
        raise HTTPException(422, "Enter a valid API key.")
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix=".social-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as output:
            json.dump({"api_key": api_key, "profile": profile}, output)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)
    return {"configured": bool(api_key and profile), "has_api_key": True, "profile": profile}


@router.get("/profiles")
async def list_profiles(request: Request):
    require_local_request(request)
    saved = credentials()
    if not saved["api_key"]:
        raise HTTPException(409, "Save your Upload-Post API key first.")
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=False, trust_env=False) as client:
            response = await client.get("https://api.upload-post.com/api/uploadposts/users",
                headers={"Authorization": "Apikey " + saved["api_key"]})
        if response.status_code == 401:
            raise HTTPException(401, "Upload-Post rejected this API key. Check it in Settings.")
        if response.status_code != 200:
            raise HTTPException(502, f"Upload-Post profile lookup failed (HTTP {response.status_code}).")
        data = response.json()
        profiles = data.get("profiles", []) if isinstance(data, dict) else []
        safe = []
        for profile in profiles[:100]:
            if not isinstance(profile, dict) or not profile.get("username"):
                continue
            accounts = profile.get("social_accounts") or {}
            connected = sorted(name for name, account in accounts.items()
                               if account and isinstance(account, (dict, str)))
            safe.append({"username": str(profile["username"])[:256],
                         "display_name": str(profile.get("display_name") or "")[:256],
                         "connected_platforms": connected,
                         "reauth_required": bool(profile.get("reauth_required"))})
        return {"profiles": safe}
    except HTTPException:
        raise
    except (httpx.HTTPError, ValueError, TypeError):
        raise HTTPException(502, "Could not read profiles from Upload-Post.")
