"""Independent local scheduled-post queue. No cloud modules or stored secrets.

Exactly-once remote delivery cannot be promised by an unverified third-party
API. An interrupted/ambiguous send is held for review, never blindly retried.
"""
import asyncio
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import time
import uuid

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field


PLATFORMS = {"youtube", "instagram", "tiktok", "facebook", "linkedin", "threads", "bluesky", "pinterest", "x"}


class ScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")
    clip_index: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=2000)
    platforms: list[str] = Field(min_length=1, max_length=9)
    scheduled_at: datetime
    provider: str = "upload-post"
    # Client-generated UUID makes a repeated HTTP submission idempotent.
    client_request_id: uuid.UUID


class RetryBeforeSend(Exception):
    """No remote submission occurred; retry is safe."""


class NeedsReview(Exception):
    """Submission outcome cannot be established safely."""


class UploadPostAdapter:
    def __init__(self, get_credentials=None):
        self.get_credentials = get_credentials or self._environment_credentials

    @staticmethod
    def _environment_credentials():
        return {"api_key": os.getenv("UPLOAD_POST_API_KEY", ""),
                "profile": os.getenv("UPLOAD_POST_PROFILE", "")}

    def configured(self):
        credentials = self.get_credentials()
        return bool(credentials.get("api_key") and credentials.get("profile"))

    def send(self, item, file):
        credentials = self.get_credentials()
        if not credentials.get("api_key") or not credentials.get("profile"):
            raise ValueError("Upload-Post credentials are not configured")
        try:
            with file.open("rb") as video, httpx.Client(timeout=180) as client:
                response = client.post("https://api.upload-post.com/api/upload",
                    headers={"Authorization": f"Apikey {credentials['api_key']}"},
                    data={"user": credentials["profile"], "title": item["title"],
                          "platform[]": item["platforms"], "async_upload": "false"},
                    files={"video": (file.name, video, "video/mp4")})
        except (httpx.ConnectError, httpx.ConnectTimeout) as error:
            raise RetryBeforeSend("Provider connection failed before upload") from error
        except httpx.HTTPError as error:
            raise NeedsReview("Upload outcome unknown; inspect provider before rescheduling") from error
        if response.status_code >= 500:
            raise NeedsReview("Provider server error; delivery outcome unknown")
        if response.status_code >= 400:
            raise ValueError(f"Provider rejected request (HTTP {response.status_code})")
        try:
            data = response.json()
        except ValueError as error:
            raise NeedsReview("Provider returned an unreadable delivery result") from error
        # Do not confuse a queue acknowledgement with a published video.
        if data.get("request_id") or data.get("status") in {"pending", "processing", "queued"}:
            raise NeedsReview("Provider accepted asynchronous work; verify delivery in provider dashboard")
        if data.get("success") is not True:
            raise NeedsReview("Provider did not explicitly confirm successful delivery")
        return {"success": True}


class PostizAdapter:
    """Submit a finished local clip to the bundled Postiz public API."""
    def __init__(self, settings_loader=None):
        self.settings_loader = settings_loader

    def _settings(self):
        if self.settings_loader:
            return self.settings_loader()
        from postiz_settings import settings
        return settings()

    def _config(self):
        value = self._settings()
        return {"api_key": str(value.get("api_key") or ""),
                "url": os.environ.get("PRODUCT_POSTIZ_URL", "http://postiz:5000").rstrip("/")}

    def configured(self):
        return bool(self._config()["api_key"])

    @staticmethod
    def _provider_settings(platform, title):
        if platform == "youtube":
            return {"__type": "youtube", "title": title[:100], "type": "public", "tags": []}
        if platform == "instagram":
            return {"__type": "instagram", "post_type": "post"}
        if platform == "facebook":
            return {"__type": "facebook", "post_type": "post"}
        if platform == "tiktok":
            return {"__type": "tiktok", "title": title[:90], "privacy_level": "PUBLIC_TO_EVERYONE",
                    "duet": False, "stitch": False, "comment": True, "video_made_with_ai": "no"}
        if platform == "x":
            return {"__type": "x", "who_can_reply_post": "everyone", "post_type": "post"}
        if platform == "threads":
            return {"__type": "threads"}
        if platform == "linkedin":
            return {"__type": "linkedin", "post_as_images_carousel": False}
        return {"__type": platform}

    def send(self, item, file):
        config = self._config()
        if not config["api_key"]:
            raise ValueError("Save a Postiz API key in Settings first")
        headers = {"Authorization": config["api_key"]}
        try:
            with file.open("rb") as video, httpx.Client(timeout=180, follow_redirects=False, trust_env=False) as client:
                upload = client.post(config["url"] + "/api/public/v1/upload", headers=headers,
                                     files={"file": (file.name, video, "video/mp4")})
                if upload.status_code >= 400:
                    raise ValueError(f"Postiz media upload rejected (HTTP {upload.status_code})")
                media = upload.json()
                integrations = client.get(config["url"] + "/api/public/v1/integrations", headers=headers)
                if integrations.status_code >= 400:
                    raise ValueError("Postiz could not list connected channels")
                channels = integrations.json()
                wanted = set(item["platforms"])
                selected = [channel for channel in channels if channel.get("identifier") in wanted and not channel.get("disabled")]
                missing = sorted(wanted - {channel.get("identifier") for channel in selected})
                if missing:
                    raise ValueError("Connect these Postiz channels first: " + ", ".join(missing))
                posts = [{"integration": {"id": channel["id"]},
                          "value": [{"content": item["title"], "image": [media]}],
                          "settings": self._provider_settings(channel["identifier"], item["title"])}
                         for channel in selected]
                response = client.post(config["url"] + "/api/public/v1/posts", headers={**headers, "Content-Type": "application/json"},
                                       json={"type": "schedule", "date": item["scheduled_at"], "shortLink": False, "tags": [], "posts": posts})
        except (httpx.ConnectError, httpx.ConnectTimeout) as error:
            raise RetryBeforeSend("Postiz is unavailable before submission") from error
        except httpx.HTTPError as error:
            raise NeedsReview("Postiz request outcome is unknown; inspect its calendar") from error
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(str(error)) from error
        if response.status_code >= 500:
            raise NeedsReview("Postiz returned a server error; inspect its calendar")
        if response.status_code >= 400:
            try:
                detail = response.json().get("msg") or response.json().get("message")
            except ValueError:
                detail = None
            raise ValueError(detail or f"Postiz rejected the post (HTTP {response.status_code})")
        return {"success": True, "provider": "postiz"}


class LocalScheduler:
    def __init__(self, database, resolve_clip, adapter=None, adapters=None, clock=time.time):
        self.database = str(database)
        self.resolve_clip = resolve_clip  # trusted callback(job_id, index) -> existing local Path
        self.adapter = adapter or UploadPostAdapter()
        self.adapters = adapters or {"upload-post": self.adapter}
        self.adapter_name = next(iter(self.adapters), "upload-post")
        self.clock = clock
        self.task = None
        Path(database).parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS schedules (
                id TEXT PRIMARY KEY, request_key TEXT UNIQUE NOT NULL, payload TEXT NOT NULL,
                due REAL NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                message TEXT, created REAL NOT NULL, updated REAL NOT NULL)""")
            db.commit()

    def connect(self):
        db = sqlite3.connect(self.database, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def recover(self):
        with closing(self.connect()) as db:
            db.execute("UPDATE schedules SET status='needs_review', message=?, updated=? WHERE status='running'",
                ("Worker interrupted during submission; verify provider before rescheduling", self.clock()))
            db.commit()

    def add(self, request):
        if request.provider not in {"upload-post", "postiz"}:
            raise HTTPException(422, "Unsupported publishing provider")
        if not set(request.platforms) <= PLATFORMS or len(set(request.platforms)) != len(request.platforms):
            raise HTTPException(422, "Unsupported or duplicate platforms")
        if request.scheduled_at.tzinfo is None:
            raise HTTPException(422, "scheduled_at must include a timezone")
        if request.scheduled_at.timestamp() <= self.clock():
            raise HTTPException(422, "Choose a future publishing time")
        adapter = self.adapters.get(request.provider)
        if adapter is None:
            raise HTTPException(422, "Unsupported publishing provider")
        if not adapter.configured():
            raise HTTPException(409, "Configure the selected publishing provider first")
        file = Path(self.resolve_clip(request.job_id, request.clip_index))
        if not file.is_file() or file.is_symlink():
            raise HTTPException(404, "Generated clip is not available locally")
        payload = request.model_dump(mode="json")
        encoded = json.dumps(payload, sort_keys=True)
        now = self.clock()
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT * FROM schedules WHERE request_key=?", (str(request.client_request_id),)).fetchone()
            if prior:
                if prior["payload"] != encoded:
                    raise HTTPException(409, "Request ID was already used for different content")
                return self.public(prior)
            identifier = str(uuid.uuid4())
            db.execute("INSERT INTO schedules VALUES (?,?,?,?,?,0,NULL,?,?)",
                (identifier, str(request.client_request_id), encoded, request.scheduled_at.timestamp(), "queued", now, now))
            db.commit()
            return self.public(db.execute("SELECT * FROM schedules WHERE id=?", (identifier,)).fetchone())

    def public(self, row):
        data = json.loads(row["payload"])
        data.update(id=row["id"], status=row["status"], attempts=row["attempts"], message=row["message"])
        return data

    def list(self):
        with closing(self.connect()) as db:
            return [self.public(r) for r in db.execute("SELECT * FROM schedules ORDER BY created DESC LIMIT 1000")]

    def cancel(self, identifier):
        with closing(self.connect()) as db:
            changed = db.execute("UPDATE schedules SET status='cancelled', updated=? WHERE id=? AND status='queued'", (self.clock(), identifier)).rowcount
            db.commit()
            if not changed:
                raise HTTPException(409, "Only a queued post can be cancelled")
        return {"ok": True}

    def run_once(self):
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM schedules WHERE status='queued' AND due<=? ORDER BY due LIMIT 1", (self.clock(),)).fetchone()
            if row is None:
                return False
            db.execute("UPDATE schedules SET status='running', attempts=attempts+1, updated=? WHERE id=?", (self.clock(), row["id"]))
            db.commit()
        item = json.loads(row["payload"])
        due, status, message = row["due"], "succeeded", None
        try:
            file = Path(self.resolve_clip(item["job_id"], item["clip_index"]))
            if file.is_symlink() or not file.is_file():
                raise ValueError("Generated clip no longer exists")
            adapter = self.adapters.get(item.get("provider"), self.adapter)
            adapter.send(item, file)
        except RetryBeforeSend:
            status = "queued" if row["attempts"] < 2 else "failed"
            due = self.clock() + 30 * (2 ** row["attempts"])
            message = "Provider unavailable before submission"
        except NeedsReview as error:
            status, message = "needs_review", str(error)
        except (ValueError, FileNotFoundError, HTTPException):
            status, message = "failed", "Clip unavailable or provider configuration/request rejected"
        except Exception:
            status, message = "needs_review", "Unexpected submission error; verify provider before rescheduling"
        with closing(self.connect()) as db:
            db.execute("UPDATE schedules SET status=?,message=?,due=?,updated=? WHERE id=?",
                (status, message, due, self.clock(), row["id"]))
            db.commit()
        return True

    async def start(self):
        self.recover()
        async def worker():
            while True:
                await asyncio.to_thread(self.run_once)
                await asyncio.sleep(2)
        self.task = asyncio.create_task(worker())

    async def stop(self):
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
            self.task = None


def create_router(scheduler):
    router = APIRouter()
    from model_settings import require_local_request

    @router.get("/api/product/schedules")
    def schedules(request: Request):
        require_local_request(request)
        return {"schedules": scheduler.list(), "configured": any(adapter.configured() for adapter in scheduler.adapters.values()),
                "providers": {name: adapter.configured() for name, adapter in scheduler.adapters.items()},
                "provider": scheduler.adapter_name, "direct_connectors_available": "postiz" in scheduler.adapters}

    @router.post("/api/product/schedules", status_code=201)
    def schedule(payload: ScheduleRequest, request: Request):
        require_local_request(request)
        return scheduler.add(payload)

    @router.delete("/api/product/schedules/{identifier}")
    def cancel(identifier: str, request: Request):
        require_local_request(request)
        return scheduler.cancel(identifier)

    return router
