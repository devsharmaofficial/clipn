"""Local YouTube RSS monitor and opt-in automatic clip submission.

This deliberately does not connect to a social network. Posting remains an
explicit separate scheduling action, so enabling a feed monitor cannot publish
anything by surprise.
"""
from __future__ import annotations

import asyncio
from contextlib import closing
from datetime import datetime, timedelta
import os
from pathlib import Path
import re
import sqlite3
import time
import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import xml.etree.ElementTree as ET

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from model_settings import require_local_request

CHANNEL_ID = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
ATOM = "{http://www.w3.org/2005/Atom}"
YT = "{http://www.youtube.com/xml/schemas/2015}"


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = False
    channel_id: str = ""
    rights_ack: bool = False
    autopublish: bool = False
    publish_platforms: list[str] = Field(default_factory=lambda: ["youtube"], max_length=9)
    publish_timezone: str = Field(default="UTC", max_length=80)
    publish_hour: int = Field(default=10, ge=0, le=23)


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    video_id: str = Field(pattern=r"^[A-Za-z0-9_-]{11}$")


class LocalAutopilot:
    def __init__(self, database: str, api_base: str = "http://127.0.0.1:8000", post_scheduler=None):
        self.database = str(database)
        self.api_base = api_base.rstrip("/")
        self.post_scheduler = post_scheduler
        self.task: asyncio.Task | None = None
        Path(database).parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS settings (
                    id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL,
                    last_error TEXT, checked REAL);
                CREATE TABLE IF NOT EXISTS videos (
                    channel_id TEXT NOT NULL, video_id TEXT NOT NULL, title TEXT NOT NULL,
                    url TEXT NOT NULL, published TEXT, status TEXT NOT NULL,
                    job_id TEXT, error TEXT, updated REAL NOT NULL,
                    auto_scheduled INTEGER NOT NULL DEFAULT 0, auto_base REAL,
                    PRIMARY KEY(channel_id, video_id));
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(videos)")}
            if "auto_scheduled" not in columns:
                db.execute("ALTER TABLE videos ADD COLUMN auto_scheduled INTEGER NOT NULL DEFAULT 0")
            if "auto_base" not in columns:
                db.execute("ALTER TABLE videos ADD COLUMN auto_base REAL")
            db.commit()
            if not db.execute("SELECT 1 FROM settings WHERE id=1").fetchone():
                db.execute("INSERT INTO settings(id,payload) VALUES(1,?)", ('{"enabled":false,"channel_id":"","rights_ack":false,"autopublish":false,"publish_platforms":["youtube"],"publish_timezone":"UTC","publish_hour":10}',))
                db.commit()

    def connect(self):
        db = sqlite3.connect(self.database, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def settings(self):
        with closing(self.connect()) as db:
            row = db.execute("SELECT payload,last_error,checked FROM settings WHERE id=1").fetchone()
            settings = Settings.model_validate_json(row["payload"]).model_dump()
            return {**settings, "last_error": row["last_error"], "checked": row["checked"]}

    async def update(self, data: Settings):
        data = data.model_copy(update={"channel_id": data.channel_id.strip()})
        if data.channel_id and not CHANNEL_ID.fullmatch(data.channel_id):
            raise HTTPException(422, "Enter a YouTube channel ID beginning with UC (24 characters).")
        if data.enabled and (not data.channel_id or not data.rights_ack):
            raise HTTPException(422, "Add a channel ID and confirm you own the videos or have permission to process them.")
        from product_scheduler import PLATFORMS
        if not data.publish_platforms or len(set(data.publish_platforms)) != len(data.publish_platforms) or not set(data.publish_platforms) <= PLATFORMS:
            raise HTTPException(422, "Choose one or more supported publishing platforms.")
        try:
            ZoneInfo(data.publish_timezone)
        except (ZoneInfoNotFoundError, ValueError):
            raise HTTPException(422, "Choose a valid time zone.")
        if data.autopublish:
            if not data.enabled or not data.rights_ack:
                raise HTTPException(422, "Enable the channel monitor and confirm content rights before auto-publishing.")
            if not self.post_scheduler or not self.post_scheduler.adapter.configured():
                raise HTTPException(409, "Configure social publishing credentials before enabling auto-publishing.")
        old = self.settings()
        if data.enabled and (not old["enabled"] or old["channel_id"] != data.channel_id):
            # Baseline current uploads first; turning the feature on must not
            # unexpectedly enqueue a channel's entire existing back catalogue.
            entries = await self.fetch_feed(data.channel_id)
            if entries is None:
                raise HTTPException(503, "Could not read this channel feed. Check the channel ID and try again.")
            self.store_entries(data.channel_id, entries, baseline=True)
        import json
        with closing(self.connect()) as db:
            if data.autopublish and not old.get("autopublish"):
                # Opt-in applies to future completed jobs only. Existing
                # projects are never silently queued for posting.
                db.execute("UPDATE videos SET auto_scheduled=1 WHERE channel_id=? AND status='completed'",
                           (data.channel_id,))
            db.execute("UPDATE settings SET payload=?,last_error=NULL WHERE id=1", (json.dumps(data.model_dump()),))
            db.commit()
        return self.settings()

    async def fetch_feed(self, channel_id: str):
        if not CHANNEL_ID.fullmatch(channel_id or ""):
            return []
        url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=False, trust_env=False) as client:
                response = await client.get(url, headers={"Accept": "application/atom+xml"})
            if response.status_code != 200 or len(response.content) > 512_000:
                raise ValueError("YouTube did not return a usable channel feed.")
            root = ET.fromstring(response.content)
            entries = []
            for entry in root.findall(f"{ATOM}entry")[:30]:
                video_id = (entry.findtext(f"{YT}videoId") or "").strip()
                title = (entry.findtext(f"{ATOM}title") or "Untitled video").strip()[:500]
                published = (entry.findtext(f"{ATOM}published") or "")[:80]
                if VIDEO_ID.fullmatch(video_id):
                    entries.append({"video_id": video_id, "title": title,
                                    "published": published,
                                    "url": f"https://www.youtube.com/watch?v={video_id}"})
            return entries
        except (httpx.HTTPError, ET.ParseError, ValueError) as error:
            with closing(self.connect()) as db:
                db.execute("UPDATE settings SET last_error=?,checked=? WHERE id=1",
                           (str(error)[:500], time.time()))
                db.commit()
            return None

    def store_entries(self, channel_id, entries, baseline=False):
        new_ids = []
        with closing(self.connect()) as db:
            for item in entries:
                prior = db.execute("SELECT 1 FROM videos WHERE channel_id=? AND video_id=?",
                                   (channel_id, item["video_id"])).fetchone()
                if prior:
                    db.execute("UPDATE videos SET title=?,url=?,published=?,updated=? WHERE channel_id=? AND video_id=?",
                               (item["title"], item["url"], item["published"], time.time(), channel_id, item["video_id"]))
                else:
                    db.execute("INSERT INTO videos(channel_id,video_id,title,url,published,status,updated) VALUES(?,?,?,?,?,?,?)",
                               (channel_id, item["video_id"], item["title"], item["url"], item["published"],
                                "available" if baseline else "new", time.time()))
                    if not baseline:
                        new_ids.append(item["video_id"])
            db.execute("UPDATE settings SET last_error=NULL,checked=? WHERE id=1", (time.time(),))
            db.commit()
        return new_ids

    async def run_video(self, video_id: str):
        settings = self.settings()
        with closing(self.connect()) as db:
            row = db.execute("SELECT * FROM videos WHERE channel_id=? AND video_id=?",
                             (settings["channel_id"], video_id)).fetchone()
            if not row:
                raise HTTPException(404, "Video is not in the configured channel feed")
            if not settings["rights_ack"]:
                raise HTTPException(409, "Confirm you own these videos or have permission before processing.")
            if row["status"] in {"submitting", "queued", "processing", "completed"}:
                return dict(row)
            db.execute("UPDATE videos SET status='submitting',error=NULL,updated=? WHERE channel_id=? AND video_id=?",
                       (time.time(), settings["channel_id"], video_id))
            db.commit()
        try:
            async with httpx.AsyncClient(timeout=180, follow_redirects=False, trust_env=False) as client:
                response = await client.post(self.api_base + "/api/process",
                    json={"url": row["url"], "acknowledged": True},
                    headers={"User-Agent": "ClipFoundry Local Autopilot"})
            body = response.json()
            if response.status_code >= 400:
                detail = body.get("detail", "Clip job was rejected") if isinstance(body, dict) else "Clip job was rejected"
                raise ValueError(str(detail)[:500])
            job_id = str(body["job_id"])
            status = "queued"
            error = None
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            status, job_id, error = "failed", None, str(exc)[:500]
        with closing(self.connect()) as db:
            db.execute("UPDATE videos SET status=?,job_id=?,error=?,updated=? WHERE channel_id=? AND video_id=?",
                       (status, job_id, error, time.time(), settings["channel_id"], video_id))
            db.commit()
        return {**dict(row), "status": status, "job_id": job_id, "error": error}

    async def sync_once(self):
        settings = self.settings()
        if not settings["enabled"] or not settings["channel_id"]:
            return
        entries = await self.fetch_feed(settings["channel_id"])
        if entries is None:
            return
        fresh = self.store_entries(settings["channel_id"], entries)
        for video_id in fresh[:1]:
            await self.run_video(video_id)
        # Keep visible job state current. Auto-publishing, when enabled, is a
        # separate explicit opt-in; otherwise completed jobs are only saved.
        with closing(self.connect()) as db:
            rows = db.execute("SELECT video_id,job_id FROM videos WHERE channel_id=? AND status IN ('queued','processing') AND job_id IS NOT NULL",
                              (settings["channel_id"],)).fetchall()
        for row in rows:
            try:
                async with httpx.AsyncClient(timeout=10, trust_env=False) as client:
                    response = await client.get(f"{self.api_base}/api/status/{row['job_id']}")
                data = response.json() if response.status_code == 200 else {}
                status = data.get("status")
                if status in {"completed", "complete"}:
                    new_status, error = "completed", None
                elif status in {"failed", "error"}:
                    new_status, error = "failed", "Clip processing failed; inspect the project logs."
                else:
                    new_status, error = status if status in {"queued", "processing"} else "processing", None
                with closing(self.connect()) as db:
                    db.execute("UPDATE videos SET status=?,error=?,updated=? WHERE channel_id=? AND video_id=?",
                               (new_status, error, time.time(), settings["channel_id"], row["video_id"]))
                    db.commit()
                if new_status == "completed" and settings.get("autopublish") and self.post_scheduler:
                    await self.schedule_completed(row["video_id"], row["job_id"], data.get("result") or {}, settings)
            except httpx.HTTPError:
                continue

    async def schedule_completed(self, video_id, job_id, result, settings):
        clips = result.get("clips") or []
        if not clips:
            return
        with closing(self.connect()) as db:
            row = db.execute("SELECT auto_scheduled,auto_base FROM videos WHERE channel_id=? AND video_id=?",
                             (settings["channel_id"], video_id)).fetchone()
            if not row or row["auto_scheduled"]:
                return
            base = row["auto_base"] or time.time()
            db.execute("UPDATE videos SET auto_base=? WHERE channel_id=? AND video_id=?",
                       (base, settings["channel_id"], video_id))
            db.commit()
        zone = ZoneInfo(settings["publish_timezone"])
        local_base = datetime.fromtimestamp(base, zone)
        first = local_base.replace(hour=settings["publish_hour"], minute=0, second=0, microsecond=0)
        if first <= local_base:
            first += timedelta(days=1)
        from product_scheduler import ScheduleRequest
        for index, clip in enumerate(clips):
            try:
                item = ScheduleRequest(job_id=job_id, clip_index=index,
                    title=str(clip.get("video_title_for_youtube_short") or clip.get("title") or f"Clip {index + 1}")[:2000],
                    platforms=settings["publish_platforms"], scheduled_at=first + timedelta(days=index),
                    client_request_id=uuid.uuid5(uuid.NAMESPACE_URL, f"clipfoundry-autopilot:{video_id}:{index}"))
                await asyncio.to_thread(self.post_scheduler.add, item)
            except Exception as error:
                with closing(self.connect()) as db:
                    db.execute("UPDATE videos SET error=?,updated=? WHERE channel_id=? AND video_id=?",
                               (f"Auto-publish scheduling paused: {str(error)[:350]}", time.time(), settings["channel_id"], video_id))
                    db.commit()
                return
        with closing(self.connect()) as db:
            db.execute("UPDATE videos SET auto_scheduled=1,error=NULL,updated=? WHERE channel_id=? AND video_id=?",
                       (time.time(), settings["channel_id"], video_id))
            db.commit()

    async def refresh_feed(self):
        settings = self.settings()
        if not settings["channel_id"]:
            return []
        entries = await self.fetch_feed(settings["channel_id"])
        if entries is None:
            raise HTTPException(503, "Could not read the channel feed. Check your connection and try again.")
        if settings["enabled"]:
            await self.sync_once()
        else:
            self.store_entries(settings["channel_id"], entries, baseline=True)
        return await self.videos()

    async def videos(self):
        settings = self.settings()
        with closing(self.connect()) as db:
            rows = db.execute("SELECT video_id,title,url,published,status,job_id,error,updated FROM videos WHERE channel_id=? ORDER BY published DESC,updated DESC LIMIT 50",
                              (settings["channel_id"],)).fetchall()
            return [dict(row) for row in rows]

    async def start(self):
        async def loop():
            while True:
                try:
                    await self.sync_once()
                except Exception as error:
                    with closing(self.connect()) as db:
                        db.execute("UPDATE settings SET last_error=?,checked=? WHERE id=1", (str(error)[:500], time.time()))
                        db.commit()
                await asyncio.sleep(300)
        self.task = asyncio.create_task(loop())

    async def stop(self):
        if self.task:
            self.task.cancel()
            try: await self.task
            except asyncio.CancelledError: pass
            self.task = None


def create_router(autopilot: LocalAutopilot):
    router = APIRouter(prefix="/api/product/autopilot", tags=["Local autopilot"])

    @router.get("")
    def get_settings(request: Request):
        require_local_request(request)
        settings = autopilot.settings()
        settings["social_configured"] = bool(autopilot.post_scheduler and autopilot.post_scheduler.adapter.configured())
        return {"settings": settings}

    @router.put("")
    async def update_settings(data: Settings, request: Request):
        require_local_request(request)
        settings = await autopilot.update(data)
        settings["social_configured"] = bool(autopilot.post_scheduler and autopilot.post_scheduler.adapter.configured())
        return {"settings": settings}

    @router.get("/videos")
    async def videos(request: Request):
        require_local_request(request)
        return {"videos": await autopilot.videos()}

    @router.post("/sync")
    async def sync(request: Request):
        require_local_request(request)
        settings = autopilot.settings()
        settings["social_configured"] = bool(autopilot.post_scheduler and autopilot.post_scheduler.adapter.configured())
        return {"settings": settings, "videos": await autopilot.refresh_feed()}

    @router.post("/run")
    async def run(data: RunRequest, request: Request):
        require_local_request(request)
        return await autopilot.run_video(data.video_id)

    return router
