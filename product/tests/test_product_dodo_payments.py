import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import stat
import tempfile
import time
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
import httpx

import dodo_payments as dodo


def _sign_webhook(secret: str, msg_id: str, timestamp: int, payload_bytes: bytes) -> dict[str, str]:
    raw_secret = secret[len("whsec_"):] if secret.startswith("whsec_") else secret
    key = base64.b64decode(raw_secret)
    to_sign = f"{msg_id}.{timestamp}.".encode("utf-8") + payload_bytes
    sig = base64.b64encode(hmac.new(key, to_sign, hashlib.sha256).digest()).decode("ascii")
    return {
        "webhook-id": msg_id,
        "webhook-timestamp": str(timestamp),
        "webhook-signature": f"v1,{sig}",
    }


class DodoPaymentsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.cfg_path = Path(self.temp.name) / "dodo_payments.json"
        self.db_path = Path(self.temp.name) / "dodo_payments.sqlite3"
        self.env = patch.dict(
            os.environ,
            {
                "PRODUCT_DODO_SETTINGS": str(self.cfg_path),
                "PRODUCT_DODO_DB": str(self.db_path),
                "PRODUCT_FRONTEND_URL": "http://localhost:5176",
            },
            clear=False,
        )
        self.env.start()
        app = FastAPI()
        app.include_router(dodo.router)
        self.client = TestClient(app, base_url="http://localhost:8001")
        self.secret = "whsec_" + base64.b64encode(b"super-secret-test-signing-key-32").decode("ascii")

    def tearDown(self):
        self.client.close()
        self.env.stop()
        self.temp.cleanup()

    def test_live_keys_and_live_environment_blocked_and_secrets_redacted(self):
        live_res = self.client.put(
            "/api/product/payments/dodo/config",
            json={"api_key": "dodo_live_1234567890", "environment": "test_mode"},
        )
        self.assertEqual(live_res.status_code, 422)

        env_res = self.client.put(
            "/api/product/payments/dodo/config",
            json={"api_key": "dodo_test_1234567890", "environment": "live_mode"},
        )
        self.assertEqual(env_res.status_code, 422)

        ok_res = self.client.put(
            "/api/product/payments/dodo/config",
            json={
                "api_key": "dodo_test_secret_abc",
                "webhook_secret": self.secret,
                "default_customer_email": "creator@example.com",
                "default_customer_name": "Test User",
                "custom_products": [
                    {"product_id": "pdt_starter", "name": "Starter", "kind": "subscription", "price_label": "$12/mo"}
                ],
            },
        )
        self.assertEqual(ok_res.status_code, 200)
        body = ok_res.json()
        self.assertTrue(body["test_mode_only"])
        self.assertEqual(body["environment"], "test_mode")
        self.assertEqual(body["base_url"], "https://test.dodopayments.com")
        self.assertTrue(body["has_api_key"])
        self.assertTrue(body["has_webhook_secret"])
        self.assertNotIn("dodo_test_secret_abc", ok_res.text)
        self.assertNotIn(self.secret, ok_res.text)
        self.assertEqual(stat.S_IMODE(self.cfg_path.stat().st_mode), 0o600)

        get_res = self.client.get("/api/product/payments/dodo/config")
        self.assertEqual(get_res.status_code, 200)
        self.assertNotIn("dodo_test_secret_abc", get_res.text)
        self.assertNotIn(self.secret, get_res.text)

        # Preserves key when omitted; clears when empty string passed
        keep_res = self.client.put("/api/product/payments/dodo/config", json={"default_customer_name": "Updated"})
        self.assertTrue(keep_res.json()["has_api_key"])
        clear_res = self.client.put("/api/product/payments/dodo/config", json={"api_key": ""})
        self.assertFalse(clear_res.json()["has_api_key"])

    def test_untrusted_origin_host_and_external_return_url_rejected(self):
        self.assertEqual(
            self.client.put("/api/product/payments/dodo/config", json={}, headers={"Origin": "https://evil.example"}).status_code,
            403,
        )
        self.assertEqual(
            self.client.put("/api/product/payments/dodo/config", json={}, headers={"Host": "evil.example"}).status_code,
            403,
        )
        self.assertEqual(
            self.client.put(
                "/api/product/payments/dodo/config",
                json={"return_url": "https://evil.example/steal"},
            ).status_code,
            422,
        )

    def test_check_products_checkout_sync_portal_and_cancel_use_test_api_only(self):
        self.client.put(
            "/api/product/payments/dodo/config",
            json={
                "api_key": "dodo_test_mock_key",
                "default_customer_email": "creator@example.com",
                "default_customer_name": "Creator",
            },
        )
        requests: list[tuple[str, str, dict | None]] = []

        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.host, "test.dodopayments.com")
            self.assertEqual(request.headers.get("Authorization"), "Bearer dodo_test_mock_key")
            body = json.loads(request.content.decode("utf-8")) if request.content else None
            requests.append((request.method, request.url.path, body))

            if request.method == "GET" and request.url.path == "/products":
                return httpx.Response(200, json={
                    "items": [
                        {
                            "product_id": "pdt_creator_test",
                            "name": "Creator Monthly",
                            "description": "Test subscription plan",
                            "is_recurring": True,
                            "price": 1900,
                            "currency": "USD",
                        }
                    ]
                })
            if request.method == "POST" and request.url.path == "/checkouts":
                return httpx.Response(200, json={
                    "session_id": "cks_test_123",
                    "checkout_url": "https://test.checkout.dodopayments.com/session/cks_test_123",
                })
            if request.method == "GET" and request.url.path == "/checkouts/cks_test_123":
                return httpx.Response(200, json={
                    "id": "cks_test_123",
                    "payment_id": "pay_test_123",
                    "payment_status": "succeeded",
                    "customer_email": "creator@example.com",
                    "customer_name": "Creator",
                })
            if request.method == "GET" and request.url.path == "/payments/pay_test_123":
                return httpx.Response(200, json={
                    "payment_id": "pay_test_123",
                    "status": "succeeded",
                    "total_amount": 1900,
                    "currency": "USD",
                    "subscription_id": "sub_test_123",
                    "product_cart": [{"product_id": "pdt_creator_test", "quantity": 1}],
                    "customer": {"customer_id": "cus_test_123", "email": "creator@example.com", "name": "Creator"},
                    "invoice_url": "https://test.dodopayments.com/invoices/inv_123",
                })
            if request.method == "GET" and request.url.path == "/subscriptions/sub_test_123":
                return httpx.Response(200, json={
                    "subscription_id": "sub_test_123",
                    "status": "active",
                    "product_id": "pdt_creator_test",
                    "product_name": "Creator Monthly",
                    "customer": {"customer_id": "cus_test_123", "email": "creator@example.com", "name": "Creator"},
                    "currency": "USD",
                    "recurring_pre_tax_amount": 1900,
                    "subscription_period_interval": "Month",
                    "subscription_period_count": 1,
                    "cancel_at_next_billing_date": False,
                    "next_billing_date": "2027-01-06T00:00:00Z",
                })
            if request.method == "GET" and request.url.path in ("/payments", "/subscriptions"):
                return httpx.Response(200, json={"items": []})
            if request.method == "POST" and request.url.path == "/customers/cus_test_123/customer-portal/session":
                return httpx.Response(200, json={"link": "https://test.dodopayments.com/portal/sess_abc"})
            if request.method == "PATCH" and request.url.path == "/subscriptions/sub_test_123":
                return httpx.Response(200, json={
                    "subscription_id": "sub_test_123",
                    "status": "active",
                    "product_id": "pdt_creator_test",
                    "product_name": "Creator Monthly",
                    "customer": {"customer_id": "cus_test_123", "email": "creator@example.com"},
                    "cancel_at_next_billing_date": True,
                })
            return httpx.Response(404, json={"message": "unexpected"})

        real_async_client = httpx.AsyncClient
        with patch.object(
            dodo.httpx,
            "AsyncClient",
            side_effect=lambda **kw: real_async_client(transport=httpx.MockTransport(handler), **kw),
        ):
            check_res = self.client.post("/api/product/payments/dodo/check")
            self.assertEqual(check_res.status_code, 200)
            self.assertTrue(check_res.json()["ok"])
            self.assertEqual(check_res.json()["product_count"], 1)

            prod_res = self.client.get("/api/product/payments/dodo/products")
            self.assertEqual(prod_res.status_code, 200)
            self.assertEqual(prod_res.json()["products"][0]["product_id"], "pdt_creator_test")

            co_res = self.client.post(
                "/api/product/payments/dodo/checkout",
                json={"product_id": "pdt_creator_test", "quantity": 1},
            )
            self.assertEqual(co_res.status_code, 200)
            self.assertEqual(co_res.json()["session_id"], "cks_test_123")
            self.assertTrue(co_res.json()["test_mode"])
            checkout_req = next(b for m, p, b in requests if m == "POST" and p == "/checkouts")
            self.assertEqual(checkout_req["metadata"]["environment"], "test_mode")

            sync_res = self.client.post(
                "/api/product/payments/dodo/sync",
                json={"session_id": "cks_test_123", "include_lists": True},
            )
            self.assertEqual(sync_res.status_code, 200)
            snap = sync_res.json()
            self.assertTrue(snap["has_active_subscription"])
            self.assertEqual(snap["customer_id"], "cus_test_123")
            self.assertEqual(snap["payments"][0]["status"], "succeeded")

            portal_res = self.client.post("/api/product/payments/dodo/portal", json={})
            self.assertEqual(portal_res.status_code, 200)
            self.assertEqual(portal_res.json()["portal_url"], "https://test.dodopayments.com/portal/sess_abc")

            cancel_res = self.client.post(
                "/api/product/payments/dodo/subscriptions/sub_test_123/cancel",
                json={"cancel_at_next_billing_date": True},
            )
            self.assertEqual(cancel_res.status_code, 200)
            self.assertTrue(cancel_res.json()["latest_subscription"]["cancel_at_next_billing_date"])

    def test_webhook_signature_verification_and_idempotency(self):
        self.client.put("/api/product/payments/dodo/config", json={"webhook_secret": self.secret})
        now = int(time.time())
        event = {
            "type": "subscription.active",
            "timestamp": "2026-12-06T12:56:00Z",
            "data": {
                "subscription_id": "sub_wh_1",
                "status": "active",
                "customer_id": "cus_wh_1",
                "product_id": "pdt_wh_1",
                "next_billing_date": "2027-01-06T00:00:00Z",
            },
        }
        raw = json.dumps(event).encode("utf-8")

        # Missing / invalid signature rejected
        self.assertEqual(self.client.post("/api/product/payments/dodo/webhook", content=raw).status_code, 401)
        bad_headers = _sign_webhook(self.secret, "msg_bad", now, raw)
        bad_headers["webhook-signature"] = "v1,invalidsignature"
        self.assertEqual(
            self.client.post("/api/product/payments/dodo/webhook", content=raw, headers=bad_headers).status_code,
            401,
        )

        # Expired timestamp rejected
        old_headers = _sign_webhook(self.secret, "msg_old", now - 600, raw)
        self.assertEqual(
            self.client.post("/api/product/payments/dodo/webhook", content=raw, headers=old_headers).status_code,
            401,
        )

        # Valid signature (including multi-sig rotation header) accepted & idempotent
        headers = _sign_webhook(self.secret, "msg_ok_1", now, raw)
        headers["webhook-signature"] = "v1,rotatedold " + headers["webhook-signature"]
        res1 = self.client.post("/api/product/payments/dodo/webhook", content=raw, headers=headers)
        self.assertEqual(res1.status_code, 200)
        self.assertFalse(res1.json()["duplicate"])

        res2 = self.client.post("/api/product/payments/dodo/webhook", content=raw, headers=headers)
        self.assertEqual(res2.status_code, 200)
        self.assertTrue(res2.json()["duplicate"])

        snap = self.client.get("/api/product/payments/dodo/status").json()
        self.assertTrue(snap["has_active_subscription"])
        self.assertEqual(snap["active_subscription"]["subscription_id"], "sub_wh_1")
        self.assertEqual(len(snap["webhook_events"]), 1)

    def test_ultra_checkout_auto_creates_then_reuses_product_in_test_mode(self):
        self.client.put("/api/product/payments/dodo/config", json={"api_key": "dodo_test_ultra_key"})
        created_products = []
        created_checkouts = []
        products_list: list[dict] = []

        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.url.host, "test.dodopayments.com")
            body = json.loads(request.content.decode("utf-8")) if request.content else None
            if request.method == "GET" and request.url.path == "/products":
                return httpx.Response(200, json={"items": products_list})
            if request.method == "POST" and request.url.path == "/products":
                created_products.append(body)
                new_item = {
                    "product_id": "pdt_ultra_auto_1",
                    "name": body["name"],
                    "is_recurring": True,
                    "price": 1900,
                    "currency": "USD",
                    "metadata": body.get("metadata", {}),
                }
                products_list.append(new_item)
                return httpx.Response(200, json=new_item)
            if request.method == "POST" and request.url.path == "/checkouts":
                created_checkouts.append(body)
                return httpx.Response(200, json={
                    "session_id": f"cks_ultra_{len(created_checkouts)}",
                    "checkout_url": f"https://test.checkout.dodopayments.com/session/cks_ultra_{len(created_checkouts)}",
                })
            return httpx.Response(404, json={"message": "not found"})

        real_async_client = httpx.AsyncClient
        with patch.object(
            dodo.httpx,
            "AsyncClient",
            side_effect=lambda **kw: real_async_client(transport=httpx.MockTransport(handler), **kw),
        ):
            plan_res = self.client.get("/api/product/payments/dodo/ultra-plan")
            self.assertEqual(plan_res.status_code, 200)
            self.assertEqual(plan_res.json()["price_cents"], 1900)
            self.assertTrue(plan_res.json()["checkout_ready"])

            first = self.client.post("/api/product/payments/dodo/ultra-checkout", json={"source": "website_pricing"})
            self.assertEqual(first.status_code, 200)
            self.assertEqual(first.json()["product_id"], "pdt_ultra_auto_1")
            self.assertEqual(first.json()["plan"], "ultra")
            self.assertTrue(first.json()["checkout_url"].startswith("https://test.checkout.dodopayments.com/"))
            self.assertEqual(len(created_products), 1)
            self.assertEqual(created_products[0]["price"]["price"], 1900)
            self.assertEqual(created_products[0]["price"]["payment_frequency_interval"], "Month")

            # Second click reuses cached Ultra product without creating another one
            second = self.client.post("/api/product/payments/dodo/ultra-checkout", json={"source": "app_ultra_tab"})
            self.assertEqual(second.status_code, 200)
            self.assertEqual(second.json()["product_id"], "pdt_ultra_auto_1")
            self.assertEqual(len(created_products), 1)
            self.assertEqual(len(created_checkouts), 2)


class AppIntegrationTests(unittest.TestCase):
    def test_app_denylist_and_webhook_guard_exemption(self):
        with tempfile.TemporaryDirectory() as tmp:
            secret = "whsec_" + base64.b64encode(b"app-level-webhook-secret-32bytes").decode("ascii")
            env_patch = {
                "BILLING_ENABLED": "0",
                "PRODUCT_MODEL_SETTINGS": str(Path(tmp) / "model.json"),
                "PRODUCT_SOCIAL_SETTINGS": str(Path(tmp) / "social.json"),
                "PRODUCT_POSTIZ_SETTINGS": str(Path(tmp) / "postiz.json"),
                "PRODUCT_DODO_SETTINGS": str(Path(tmp) / "dodo_payments.json"),
                "PRODUCT_DODO_DB": str(Path(tmp) / "dodo_payments.sqlite3"),
                "DODO_PAYMENTS_API_KEY": "dodo_test_env_secret",
                "DODO_PAYMENTS_WEBHOOK_KEY": secret,
            }
            with patch.dict(os.environ, env_patch, clear=False):
                import app as app_module

                sub_env = app_module.child_env()
                self.assertNotIn("DODO_PAYMENTS_API_KEY", sub_env)
                self.assertNotIn("DODO_PAYMENTS_WEBHOOK_KEY", sub_env)
                self.assertNotIn("DODO_PAYMENTS_WEBHOOK_SECRET", sub_env)

                client = TestClient(app_module.app, base_url="http://localhost:8001")
                # Config endpoint must reject non-localhost Host
                self.assertEqual(
                    client.put(
                        "/api/product/payments/dodo/config",
                        json={},
                        headers={"Host": "evil.example"},
                    ).status_code,
                    403,
                )
                # Webhook endpoint is reachable across hosts if cryptographically signed
                event = {
                    "type": "payment.succeeded",
                    "data": {
                        "payment_id": "pay_app_1",
                        "status": "succeeded",
                        "total_amount": 1200,
                        "currency": "USD",
                        "customer": {"customer_id": "cus_app_1", "email": "a@example.com"},
                    },
                }
                raw = json.dumps(event).encode("utf-8")
                headers = _sign_webhook(secret, "msg_app_1", int(time.time()), raw)
                headers["Host"] = "tunnel.example.com"
                res = client.post("/api/product/payments/dodo/webhook", content=raw, headers=headers)
                self.assertEqual(res.status_code, 200)
                self.assertTrue(res.json()["received"])

                # Invalid signature still blocked with 401
                bad = dict(headers)
                bad["webhook-signature"] = "v1,tampered"
                self.assertEqual(
                    client.post("/api/product/payments/dodo/webhook", content=raw, headers=bad).status_code,
                    401,
                )
                client.close()


if __name__ == "__main__":
    unittest.main()
