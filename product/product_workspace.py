"""Independent single-user local library, backed by existing render metadata.

No cloud implementation is imported. The host supplies its core result reader.
Mount only in local mode; this router is not a multi-user authorization layer.
"""
import json
import os
import re
import shutil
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

    def info(self, job_id):
        directory = self.directory(job_id)
        path = directory / ".project-info.json"
        if path.is_symlink():
            raise HTTPException(409, "Invalid project info")
        try:
            value = json.loads(path.read_text())
            return {"source": value.get("source"), "draft": value.get("draft") is True}
        except (FileNotFoundError, ValueError, TypeError, AttributeError):
            # Older projects predate the sidecar. Their render metadata still
            # records the original downloaded or uploaded source filename.
            for metadata in directory.glob("*_metadata.json"):
                try:
                    name = json.loads(metadata.read_text()).get("source_video")
                    if name:
                        return {"source": {"kind": "file", "label": Path(name).name},
                                "draft": False}
                except (OSError, ValueError, TypeError, AttributeError):
                    continue
            return {"source": None, "draft": False}

    def mark_draft(self, job_id, draft=True):
        with self.lock:
            self.result(job_id)
            directory = self.directory(job_id)
            info = self.info(job_id)
            info["draft"] = bool(draft)
            fd, tmp = tempfile.mkstemp(prefix=".project-info-", dir=directory)
            try:
                with os.fdopen(fd, "w") as output:
                    json.dump(info, output)
                    output.flush()
                    os.fsync(output.fileno())
                os.replace(tmp, directory / ".project-info.json")
            finally:
                if os.path.exists(tmp):
                    os.unlink(tmp)
            return {"ok": True, **info}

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
                # Keep the project visible even when a clip file is temporarily
                # unavailable or was cleaned up. The project itself is the unit
                # shown in the library; individual videos are its children.
                title = (project_videos[0]["title"] if project_videos
                         else directory.name)
                info = self.info(directory.name)
                projects.append({"job_id": directory.name, "title": title,
                    "created_at": created, "clip_count": len(project_videos),
                    **info})
                videos.extend(project_videos)
            except (HTTPException, OSError, ValueError, TypeError):
                continue
        return sorted(projects, key=lambda p: p["created_at"], reverse=True), sorted(videos, key=lambda p: p["created_at"], reverse=True)

    def delete(self, job_id):
        """Remove one local project and its uploaded source files."""
        directory = self.directory(job_id)
        shutil.rmtree(directory)
        for path in self.root.parent.joinpath("uploads").glob(f"{job_id}_*"):
            if path.is_file() or path.is_symlink():
                path.unlink()
        return {"ok": True, "job_id": job_id}


def create_router(workspace):
    router = APIRouter()

    @router.get("/api/projects")
    def projects(request: Request):
        require_local_request(request)
        return {"projects": workspace.inventory()[0]}

    @router.get("/api/projects/{job_id}/info")
    def project_info(job_id: str, request: Request):
        require_local_request(request)
        workspace.result(job_id)
        return workspace.info(job_id)

    @router.get("/api/history")
    def history(request: Request):
        require_local_request(request)
        return {"videos": workspace.inventory()[1]}

    @router.put("/api/projects/{job_id}/state")
    def save(job_id: str, update: StateUpdate, request: Request):
        require_local_request(request)
        return workspace.save(job_id, update)

    @router.put("/api/projects/{job_id}/draft")
    def mark_draft(job_id: str, request: Request):
        require_local_request(request)
        return workspace.mark_draft(job_id)

    @router.delete("/api/projects/{job_id}")
    def delete(job_id: str, request: Request):
        require_local_request(request)
        return workspace.delete(job_id)

    return router
