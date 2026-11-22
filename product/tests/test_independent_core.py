"""Run with python -m unittest discover -s tests -p test_independent_core.py."""
import asyncio
import importlib.util
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import httpx
import app
import local_queue


class IndependentCoreTest(unittest.TestCase):
    def test_cloud_is_not_installed(self):
        self.assertIsNone(importlib.util.find_spec("cloud"))

    def test_local_jobs_have_one_fifo_priority(self):
        self.assertFalse(local_queue.enabled())
        self.assertEqual({local_queue.effective_priority(p) for p in (0, 1, 2, 3)}, {2})
        self.assertFalse(local_queue.recent_first("normal"))
        self.assertFalse(local_queue.free_clip_cap())

    def test_local_thumbnail_has_no_duration_charge(self):
        self.assertEqual(app.thumbnail_transcribe_minutes(1000), 0)
        app._check_thumbnail_length(1000)
        self.assertGreater(app._cloud_cfg().THUMBNAIL_TITLE_MAX_CHARS, 0)

    def test_permanent_retention_defaults(self):
        self.assertEqual(app.JOB_RETENTION_SECONDS, 0)
        self.assertEqual(app.OUTPUT_MAX_GB, 0)
        self.assertEqual(app.UPLOADS_MAX_GB, 0)
        with patch.object(app.os, "listdir", side_effect=AssertionError("must not scan")):
            app._sweep_expired_job_dirs(1000000000)
            app._sweep_expired_uploads(1000000000)

    def test_upload_capacity_uses_disk_and_optional_limit(self):
        with patch.object(app.shutil, "disk_usage", return_value=SimpleNamespace(free=10**12)):
            app._check_upload_capacity(3 * 1024**3, 1024)
        with patch.object(app.shutil, "disk_usage", return_value=SimpleNamespace(free=1)):
            with self.assertRaises(app.HTTPException) as ctx:
                app._check_upload_capacity(100, 100)
            self.assertEqual(ctx.exception.status_code, 507)
        with patch.object(app, "MAX_FILE_SIZE_MB", 1):
            with self.assertRaises(app.HTTPException) as ctx:
                app._check_upload_capacity(2 * 1024**2, 100)
            self.assertEqual(ctx.exception.status_code, 413)

    def test_config_and_local_mcp(self):
        async def check():
            transport = httpx.ASGITransport(app=app.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
                response = await client.get("/api/config")
                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.json()["billingEnabled"])
                response = await client.get("/api/projects")
                self.assertEqual(response.status_code, 200)
                response = await client.post("/mcp", json={
                    "jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
                self.assertEqual(response.status_code, 200)
                self.assertIn("result", response.json())
        asyncio.run(check())


if __name__ == "__main__":
    unittest.main()
