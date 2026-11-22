"""Independent single-user local library, backed by existing render metadata.

No cloud implementation is imported. The host supplies its core result reader.
Mount only in local mode; this router is not a multi-user authorization layer.
"""
import json
import os
import re
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from model_settings import require_local_request


class ClipState(BaseModel):
    index: int = Field(ge=0)
    active_layers: dict | list | None = None
    server_file: str | None = None


class StateUpdate(BaseModel):
    clips: list[ClipState] = Field(max_length=1000)


class LocalWorkspace:
    def __init__(self, output_dir, read_result):
        self.root = Path(output_dir).resolve()
        self.read_result = read_result
        self.lock = threading.RLock()

    def directory(self, job_id):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", job_id):
            raise HTTPException(404, "Project not found")
        directory = self.root / job_id
        if directory.is_symlink() or not directory.is_dir():
            raise HTTPException(404, "Project not found")
        return directory

    def result(self, job_id):
        directory = self.directory(job_id)
        try:
            result = self.read_result(job_id, str(directory))
        except (OSError, ValueError, KeyError):
            result = None
        if not result or not result.get("clips"):
            raise HTTPException(404, "No rendered clips in this project")
        return result

    def state(self, job_id):
        path = self.directory(job_id) / ".product-state.json"
        if path.is_symlink():
            raise HTTPException(409, "Invalid state file")
        try:
            value = json.loads(path.read_text())
            return StateUpdate.model_validate(value).model_dump()
        except (FileNotFoundError, ValueError):
            return {"clips": []}

    def save(self, job_id, update):
        with self.lock:
            result = self.result(job_id)
            directory = self.directory(job_id)
            current = {clip["index"]: clip for clip in self.state(job_id)["clips"]}
            for clip in update.clips:
                if clip.index >= len(result["clips"]):
                    raise HTTPException(422, "Clip index is out of range")
                if clip.server_file:
                    name = clip.server_file
                    if Path(name).name != name or "\\" in name:
                        raise HTTPException(422, "Expected a project-local filename")
                    file = directory / name
                    if file.is_symlink() or not file.is_file():
                        raise HTTPException(422, "Edited clip file does not exist")
                current[clip.index] = clip.model_dump()
            data = {"clips": sorted(current.values(), key=lambda c: c["index"])}
            encoded = json.dumps(data)
            if len(encoded.encode()) > 2_000_000:
                raise HTTPException(413, "Editor state is too large")
            fd, tmp = tempfile.mkstemp(prefix=".state-", dir=directory)
            try:
                with os.fdopen(fd, "w") as output:
                    output.write(encoded)
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(tmp, directory / ".product-state.json")
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
            return {"ok": True, "project_state": data}

    def inventory(self):
        projects, videos = [], []
        if not self.root.exists():
            return projects, videos
        for directory in self.root.iterdir():
            try:
                result = self.result(directory.name)
                state = {c["index"]: c for c in self.state(directory.name)["clips"]}
                metadata = list(directory.glob("*_metadata.json"))
                stamp = min(p.stat().st_mtime for p in metadata) if metadata else directory.stat().st_mtime
                created = datetime.fromtimestamp(stamp, timezone.utc).isoformat()
                project_videos = []
                for index, clip in enumerate(result["clips"]):
                    original = Path(unquote(urlparse(clip.get("video_url", "")).path)).name
                    filename = state.get(index, {}).get("server_file") or original
                    file = directory / filename
                    if not filename or file.is_symlink() or not file.is_file() or file.resolve().parent != directory.resolve():
                        continue
                    url = f"/videos/{quote(directory.name)}/{quote(filename)}"
                    project_videos.append({"id": f"{directory.name}:{index}", "job_id": directory.name,
                        "clip_index": index, "title": clip.get("video_title_for_youtube_short") or "Short",
                        "filename": filename, "view_url": url, "download_url": url, "created_at": created})
                if project_videos:
                    projects.append({"job_id": directory.name, "title": project_videos[0]["title"],
                        "created_at": created, "clip_count": len(project_videos)})
                    videos.extend(project_videos)
            except (HTTPException, OSError, ValueError, TypeError):
                continue
        return sorted(projects, key=lambda p: p["created_at"], reverse=True), sorted(videos, key=lambda p: p["created_at"], reverse=True)


def create_router(workspace):
    router = APIRouter()

    @router.get("/api/projects")
    def projects(request: Request):
        require_local_request(request)
        return {"projects": workspace.inventory()[0]}

    @router.get("/api/history")
    def history(request: Request):
        require_local_request(request)
        return {"videos": workspace.inventory()[1]}

    @router.put("/api/projects/{job_id}/state")
    def save(job_id: str, update: StateUpdate, request: Request):
        require_local_request(request)
        return workspace.save(job_id, update)

    return router
