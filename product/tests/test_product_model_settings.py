import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
import httpx
import model_settings as settings


class ModelSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "model.json"
        self.env = patch.dict(os.environ, {"PRODUCT_MODEL_SETTINGS": str(self.path)})
        self.env.start()
        app = FastAPI()
        app.include_router(settings.router)
        self.app = app
        self.client = TestClient(app, base_url="http://localhost:8000")

    def tearDown(self):
        self.client.close()
        self.env.stop()
        self.temp.cleanup()

    def test_secret_is_redacted_persisted_private_and_new_jobs_inherit(self):
        before = dict(os.environ)
        response = self.client.put("/api/product/model", json={"mode": "byok",
            "base_url": "https://provider.example/v1", "model": "model-a", "api_key": "secret-value"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("secret-value", response.text)
        self.assertTrue(response.json()["has_api_key"])
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(json.loads(self.path.read_text())["api_key"], "secret-value")
        self.assertEqual(os.environ["LLM_MODEL"], "model-a")
        self.assertNotEqual(before.get("LLM_MODEL"), "model-a")
        self.assertNotIn("secret-value", self.client.get("/api/product/model").text)

    def test_secret_not_carried_to_new_endpoint_and_local_clears(self):
        payload = {"mode":"byok", "base_url":"https://one.example/v1", "model":"a", "api_key":"private"}
        self.client.put("/api/product/model", json=payload)
        payload.pop("api_key")
        self.assertTrue(self.client.put("/api/product/model", json=payload).json()["has_api_key"])
        payload["base_url"] = "https://two.example/v1"
        self.assertFalse(self.client.put("/api/product/model", json=payload).json()["has_api_key"])
        self.assertFalse(self.client.put("/api/product/model", json={}).json()["has_api_key"])

    def test_untrusted_origins_hosts_and_insecure_remote_urls_rejected(self):
        self.assertEqual(self.client.put("/api/product/model", json={},
            headers={"Origin":"https://evil.example"}).status_code, 403)
        self.assertEqual(self.client.put("/api/product/model", json={},
            headers={"Host":"evil.example"}).status_code, 403)
        for endpoint in ["http://provider.example/v1", "https://127.0.0.1/v1", "https://user:password@provider.example/v1"]:
            self.assertEqual(self.client.put("/api/product/model", json={
                "mode":"byok", "base_url":endpoint}).status_code, 422)

    def test_trusted_dashboard_origin_is_allowed(self):
        dashboard_origin = "https://dashboard.example"
        with patch.object(settings, "TRUSTED_ORIGINS", {dashboard_origin}), \
             patch.object(settings, "BROWSER_HOSTS", {"dashboard.example"}):
            response = self.client.get("/api/product/model", headers={
                "Origin": dashboard_origin,
            })
        self.assertEqual(response.status_code, 200)

    def test_trusted_proxy_host_requires_browser_origin_for_writes(self):
        dashboard_origin = "https://dashboard.example"
        proxy_host = "proxy.example"
        with patch.object(settings, "TRUSTED_ORIGINS", {dashboard_origin}), \
             patch.object(settings, "BROWSER_HOSTS", {"dashboard.example"}), \
             patch.object(settings, "PROXY_HOSTS", {proxy_host}):
            client = TestClient(self.app, base_url=f"http://{proxy_host}:8000")
            self.assertEqual(client.get("/api/product/model").status_code, 200)
            self.assertEqual(client.post("/api/product/model/check").status_code, 200)
            self.assertEqual(client.put("/api/product/model", json={}).status_code, 403)
            self.assertEqual(client.put("/api/product/model", json={}, headers={
                "Origin": dashboard_origin,
            }).status_code, 200)
            client.close()

    def test_check_lists_models_without_generation(self):
        requests = []
        def respond(request):
            requests.append(request)
            return httpx.Response(200, json={"data":[{"id":"gemma3:4b"}]})
        real_client = httpx.Client
        with patch.object(settings.httpx, "Client", side_effect=lambda **kw:
                          real_client(transport=httpx.MockTransport(respond), **kw)):
            result = settings.check_endpoint(settings.Preferences())
        self.assertTrue(result["model_available"])
        self.assertFalse(result["inference_verified"])
        self.assertEqual([r.method for r in requests], ["GET"])
        self.assertEqual(requests[0].url.path, "/v1/models")

    def test_gemini_mode_stores_key_and_uses_native_provider(self):
        response = self.client.put("/api/product/model", json={
            "mode": "gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
            "model": "gemini-2.5-flash", "api_key": "gemini-secret"})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("gemini-secret", response.text)
        self.assertEqual(os.environ["GEMINI_API_KEY"], "gemini-secret")
        self.assertEqual(os.environ["GEMINI_MODEL"], "gemini-2.5-flash")
        self.assertNotIn("LLM_BASE_URL", os.environ)
        self.assertTrue(settings.ready_status(settings.read_preferences())["model_available"])


if __name__ == "__main__":
    unittest.main()
