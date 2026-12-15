"""Dodo Payments (Test Mode Only) integration for the local Clipn product.

Strictly enforces Dodo Payments' sandbox environment (``https://test.dodopayments.com``).
Live API keys and live endpoints are explicitly rejected.
"""
from __future__ import annotations

import asyncio
import base64
from contextlib import closing
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import threading
import time
from typing import Any, Mapping
from urllib.parse import urlsplit
import weakref

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from model_settings import BROWSER_HOSTS, TRUSTED_ORIGINS, require_local_request

DODO_TEST_BASE_URL = "https://test.dodopayments.com"
DODO_ENVIRONMENT = "test_mode"
WEBHOOK_PATH = "/api/product/payments/dodo/webhook"
WEBHOOK_TOLERANCE_SECONDS = 300

ULTRA_PLAN_NAME = "Clipn Ultra"
ULTRA_PLAN_PRICE_CENTS = 1900
ULTRA_PLAN_CURRENCY = "USD"
ULTRA_PLAN_INTERVAL = "month"
ULTRA_PLAN_DESCRIPTION = (
    "Full Clipn studio workflow with priority batch exports, scheduled publishing, "
    "YouTube channel autopilot, and AI Shorts."
)

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{3,128}$")
_EMAIL_RE = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+$")
_PAYMENT_METHOD_RE = re.compile(r"^[a-z0-9_]{2,40}$")
_LIVE_KEY_PREFIX = "dodo_live_"
_TEST_KEY_PREFIX = "dodo_test_"

_settings_lock = threading.RLock()
_ultra_locks: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock]" = weakref.WeakKeyDictionary()
router = APIRouter(prefix="/api/product/payments/dodo", tags=["Dodo Payments (Test Mode)"])


def _get_ultra_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    lock = _ultra_locks.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _ultra_locks[loop] = lock
    return lock


def _key_hash(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()[:16] if api_key else ""


def default_return_url() -> str:
    frontend = os.environ.get("PRODUCT_FRONTEND_URL", "http://localhost:5176").strip().rstrip("/")
    return f"{frontend}/?dodo_return=1"


def settings_path() -> Path:
    return Path(os.environ.get("PRODUCT_DODO_SETTINGS", "output/.product/dodo_payments.json"))


def db_path() -> Path:
    return Path(os.environ.get("PRODUCT_DODO_DB", "output/.product/dodo_payments.sqlite3"))


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 for ch in value)


def _validate_test_api_key(api_key: str) -> str:
    key = api_key.strip()
    if not key:
        return ""
    if _has_control_chars(key):
        raise HTTPException(422, "API key contains invalid control characters.")
    if key.lower().startswith(_LIVE_KEY_PREFIX):
        raise HTTPException(
            422,
            "Live Dodo Payments API keys are blocked. This integration runs in test mode only.",
        )
    return key


def _decode_webhook_secret(secret: str) -> bytes:
    cleaned = secret.strip()
    if not cleaned:
        raise ValueError("Webhook secret is empty")
    raw = cleaned[len("whsec_"):] if cleaned.startswith("whsec_") else cleaned
    try:
        decoded = base64.b64decode(raw, validate=True)
    except Exception as exc:
        raise ValueError("Invalid webhook signing secret encoding") from exc
    if not decoded:
        raise ValueError("Webhook signing secret decoded to empty bytes")
    return decoded


def _validate_webhook_secret(secret: str) -> str:
    cleaned = secret.strip()
    if not cleaned:
        return ""
    if _has_control_chars(cleaned):
        raise HTTPException(422, "Webhook secret contains invalid control characters.")
    try:
        _decode_webhook_secret(cleaned)
    except ValueError as exc:
        raise HTTPException(
            422,
            "Enter a valid Dodo Payments Standard Webhooks signing secret (e.g. whsec_...).",
        ) from exc
    return cleaned


def _allowed_return_hosts() -> set[str]:
    hosts = set(BROWSER_HOSTS)
    for origin in TRUSTED_ORIGINS:
        parsed = urlsplit(origin)
        if parsed.hostname:
            hosts.add(parsed.hostname)
    frontend = os.environ.get("PRODUCT_FRONTEND_URL", "").strip()
    if frontend:
        parsed = urlsplit(frontend)
        if parsed.hostname:
            hosts.add(parsed.hostname)
    return hosts


def _validate_return_url(value: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        return default_return_url()
    if _has_control_chars(cleaned):
        raise HTTPException(422, "Return URL contains invalid characters.")
    try:
        parsed = urlsplit(cleaned)
        _ = parsed.port
    except ValueError as exc:
        raise HTTPException(422, "Enter a valid return URL.") from exc
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(422, "Return URL must use http or https.")
    if parsed.username or parsed.password:
        raise HTTPException(422, "Return URL cannot include credentials.")
    if parsed.hostname not in _allowed_return_hosts():
        raise HTTPException(
            422,
            "Return URL host must match localhost or PRODUCT_FRONTEND_URL.",
        )
    return cleaned


def _validate_email(value: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        return ""
    if _has_control_chars(cleaned) or not _EMAIL_RE.match(cleaned):
        raise HTTPException(422, "Enter a valid customer email address.")
    return cleaned


class CustomProduct(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: str = Field(pattern=r"^[A-Za-z0-9_-]{3,128}$")
    name: str = Field(min_length=1, max_length=120)
    kind: str = Field(default="subscription")
    description: str = Field(default="", max_length=300)
    price_label: str = Field(default="", max_length=40)


class DodoConfigRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    api_key: str | None = Field(default=None, max_length=8192)
    webhook_secret: str | None = Field(default=None, max_length=8192)
    return_url: str = Field(default="", max_length=1024)
    default_customer_email: str = Field(default="", max_length=320)
    default_customer_name: str = Field(default="", max_length=200)
    custom_products: list[CustomProduct] | None = Field(default=None, max_length=20)
    environment: str = Field(default=DODO_ENVIRONMENT)


class CheckoutCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: str = Field(pattern=r"^[A-Za-z0-9_-]{3,128}$")
    quantity: int = Field(default=1, ge=1, le=20)
    customer_email: str = Field(default="", max_length=320)
    customer_name: str = Field(default="", max_length=200)
    return_url: str = Field(default="", max_length=1024)
    source: str = Field(default="billing_tab", max_length=64)
    allowed_payment_method_types: list[str] | None = Field(default=None, max_length=12)
    metadata: dict[str, str | int | float | bool] | None = None


class UltraCheckoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_email: str = Field(default="", max_length=320)
    customer_name: str = Field(default="", max_length=200)
    return_url: str = Field(default="", max_length=1024)
    source: str = Field(default="website_pricing", max_length=64)


class SyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str | None = Field(default=None, max_length=128)
    payment_id: str | None = Field(default=None, max_length=128)
    subscription_id: str | None = Field(default=None, max_length=128)
    include_lists: bool = True


class PortalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customer_id: str | None = Field(default=None, max_length=128)
    return_url: str = Field(default="", max_length=1024)


class CancelSubscriptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cancel_at_next_billing_date: bool = True
    cancel_reason: str | None = Field(default=None, max_length=64)
    cancellation_comment: str | None = Field(default=None, max_length=500)


def _normalize_custom_products(raw_list: Any) -> list[dict[str, str]]:
    if not isinstance(raw_list, list):
        return []
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in raw_list[:20]:
        if isinstance(item, CustomProduct):
            item_dict = item.model_dump()
        elif isinstance(item, dict):
            item_dict = item
        else:
            continue
        pid = str(item_dict.get("product_id") or "").strip()
        name = str(item_dict.get("name") or "").strip()
        if not _ID_RE.match(pid) or not name or pid in seen:
            continue
        kind = str(item_dict.get("kind") or "subscription").strip().lower()
        if kind not in {"subscription", "one_time"}:
            kind = "subscription"
        seen.add(pid)
        out.append({
            "product_id": pid,
            "name": name[:120],
            "kind": kind,
            "description": str(item_dict.get("description") or "").strip()[:300],
            "price_label": str(item_dict.get("price_label") or "").strip()[:40],
        })
    return out


def read_settings() -> dict[str, Any]:
    with _settings_lock:
        path = settings_path()
        raw: dict[str, Any] = {}
        if path.is_file() and not path.is_symlink():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    raw = loaded
            except (OSError, ValueError, TypeError):
                raw = {}
        env_key = os.environ.get("DODO_PAYMENTS_API_KEY", "").strip()
        env_whsec = (
            os.environ.get("DODO_PAYMENTS_WEBHOOK_KEY", "").strip()
            or os.environ.get("DODO_PAYMENTS_WEBHOOK_SECRET", "").strip()
        )
        api_key = str(raw.get("api_key") or env_key or "").strip()
        if api_key.lower().startswith(_LIVE_KEY_PREFIX):
            api_key = ""
        webhook_secret = str(raw.get("webhook_secret") or env_whsec or "").strip()
        ret_url = str(raw.get("return_url") or os.environ.get("DODO_PAYMENTS_RETURN_URL", "") or "").strip()
        try:
            ret_url = _validate_return_url(ret_url)
        except HTTPException:
            ret_url = default_return_url()
        email = str(raw.get("default_customer_email") or "").strip()
        name = str(raw.get("default_customer_name") or "").strip()[:200]
        custom_products = _normalize_custom_products(raw.get("custom_products"))
        env_ultra_pid = os.environ.get("DODO_ULTRA_PRODUCT_ID", "").strip()
        ultra_product_id = env_ultra_pid if _ID_RE.match(env_ultra_pid) else str(raw.get("ultra_product_id") or "").strip()
        ultra_key_hash = str(raw.get("ultra_product_key_hash") or "").strip()
        return {
            "api_key": api_key,
            "webhook_secret": webhook_secret,
            "return_url": ret_url,
            "default_customer_email": email,
            "default_customer_name": name,
            "custom_products": custom_products,
            "ultra_product_id": ultra_product_id if _ID_RE.match(ultra_product_id) else "",
            "ultra_product_key_hash": ultra_key_hash,
        }


def write_settings(data: dict[str, Any]) -> None:
    with _settings_lock:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, temporary = tempfile.mkstemp(prefix=".dodo-", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.chmod(temporary, 0o600)
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)


def public_config(cfg: dict[str, Any]) -> dict[str, Any]:
    api_key = cfg.get("api_key") or ""
    webhook_secret = cfg.get("webhook_secret") or ""
    return {
        "test_mode_only": True,
        "environment": DODO_ENVIRONMENT,
        "base_url": DODO_TEST_BASE_URL,
        "configured": bool(api_key),
        "has_api_key": bool(api_key),
        "key_looks_test": api_key.startswith(_TEST_KEY_PREFIX) if api_key else False,
        "has_webhook_secret": bool(webhook_secret),
        "return_url": cfg.get("return_url") or default_return_url(),
        "default_customer_email": cfg.get("default_customer_email") or "",
        "default_customer_name": cfg.get("default_customer_name") or "",
        "custom_products": cfg.get("custom_products") or [],
        "webhook_path": WEBHOOK_PATH,
    }


def _connect_db() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), timeout=10)
    db.row_factory = sqlite3.Row
    db.execute(
        """CREATE TABLE IF NOT EXISTS checkout_sessions (
            session_id TEXT PRIMARY KEY,
            product_id TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            customer_email TEXT,
            customer_name TEXT,
            source TEXT,
            return_url TEXT,
            checkout_url TEXT,
            status TEXT NOT NULL,
            payment_id TEXT,
            subscription_id TEXT,
            customer_id TEXT,
            raw_json TEXT,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        )"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS payments (
            payment_id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            total_amount INTEGER,
            currency TEXT,
            customer_id TEXT,
            customer_email TEXT,
            customer_name TEXT,
            subscription_id TEXT,
            product_id TEXT,
            invoice_id TEXT,
            invoice_url TEXT,
            payment_method TEXT,
            error_code TEXT,
            error_message TEXT,
            raw_json TEXT NOT NULL,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        )"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS subscriptions (
            subscription_id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            product_id TEXT,
            product_name TEXT,
            customer_id TEXT,
            customer_email TEXT,
            customer_name TEXT,
            currency TEXT,
            recurring_pre_tax_amount INTEGER,
            interval TEXT,
            interval_count INTEGER,
            cancel_at_next_billing_date INTEGER NOT NULL DEFAULT 0,
            next_billing_date TEXT,
            cancelled_at TEXT,
            raw_json TEXT NOT NULL,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        )"""
    )
    db.execute(
        """CREATE TABLE IF NOT EXISTS webhook_events (
            webhook_id TEXT PRIMARY KEY,
            event_type TEXT NOT NULL,
            event_timestamp INTEGER NOT NULL,
            object_id TEXT,
            summary TEXT,
            payload_json TEXT NOT NULL,
            received_at REAL NOT NULL
        )"""
    )
    db.commit()
    return db


def _extract_customer(obj: Mapping[str, Any]) -> tuple[str, str, str]:
    cust = obj.get("customer") if isinstance(obj.get("customer"), Mapping) else {}
    customer_id = str(cust.get("customer_id") or obj.get("customer_id") or "").strip()
    email = str(cust.get("email") or obj.get("customer_email") or "").strip()
    name = str(cust.get("name") or obj.get("customer_name") or "").strip()
    return customer_id, email, name


def _upsert_payment_from_dodo(db: sqlite3.Connection, obj: Mapping[str, Any], now: float) -> str | None:
    payment_id = str(obj.get("payment_id") or "").strip()
    if not payment_id:
        return None
    status = str(obj.get("status") or "unknown").strip().lower()
    amount = obj.get("total_amount")
    if amount is None:
        amount = obj.get("amount")
    try:
        amount_int = int(amount) if amount is not None else None
    except (ValueError, TypeError):
        amount_int = None
    currency = str(obj.get("currency") or "").strip().upper() or None
    customer_id, customer_email, customer_name = _extract_customer(obj)
    subscription_id = str(obj.get("subscription_id") or "").strip() or None
    product_id = str(obj.get("product_id") or "").strip() or None
    if not product_id and isinstance(obj.get("product_cart"), list) and obj["product_cart"]:
        first = obj["product_cart"][0]
        if isinstance(first, Mapping):
            product_id = str(first.get("product_id") or "").strip() or None
    invoice_id = str(obj.get("invoice_id") or "").strip() or None
    invoice_url = str(obj.get("invoice_url") or "").strip() or None
    payment_method = str(obj.get("payment_method") or obj.get("payment_method_type") or "").strip() or None
    error_code = str(obj.get("error_code") or "").strip() or None
    error_message = str(obj.get("error_message") or "").strip() or None
    raw_json = json.dumps(obj, sort_keys=True)
    existing = db.execute("SELECT created_at FROM payments WHERE payment_id=?", (payment_id,)).fetchone()
    created_at = existing["created_at"] if existing else now
    db.execute(
        """INSERT OR REPLACE INTO payments (
            payment_id, status, total_amount, currency, customer_id, customer_email,
            customer_name, subscription_id, product_id, invoice_id, invoice_url,
            payment_method, error_code, error_message, raw_json, created_at, updated_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            payment_id, status, amount_int, currency, customer_id or None,
            customer_email or None, customer_name or None, subscription_id,
            product_id, invoice_id, invoice_url, payment_method, error_code,
            error_message, raw_json, created_at, now,
        ),
    )
    if subscription_id and customer_id:
        db.execute(
            "UPDATE checkout_sessions SET payment_id=COALESCE(payment_id, ?), customer_id=COALESCE(customer_id, ?), subscription_id=COALESCE(subscription_id, ?), status=?, updated_at=? WHERE payment_id=?",
            (payment_id, customer_id, subscription_id, status, now, payment_id),
        )
    elif customer_id:
        db.execute(
            "UPDATE checkout_sessions SET customer_id=COALESCE(customer_id, ?), status=?, updated_at=? WHERE payment_id=?",
            (customer_id, status, now, payment_id),
        )
    return payment_id


def _upsert_subscription_from_dodo(db: sqlite3.Connection, obj: Mapping[str, Any], now: float) -> str | None:
    subscription_id = str(obj.get("subscription_id") or "").strip()
    if not subscription_id:
        return None
    status = str(obj.get("status") or "pending").strip().lower()
    product_id = str(obj.get("product_id") or "").strip() or None
    product_name = str(obj.get("product_name") or "").strip() or None
    customer_id, customer_email, customer_name = _extract_customer(obj)
    currency = str(obj.get("currency") or "").strip().upper() or None
    amount = obj.get("recurring_pre_tax_amount")
    try:
        amount_int = int(amount) if amount is not None else None
    except (ValueError, TypeError):
        amount_int = None
    interval = str(obj.get("subscription_period_interval") or "").strip() or None
    interval_count = obj.get("subscription_period_count")
    try:
        interval_count_int = int(interval_count) if interval_count is not None else None
    except (ValueError, TypeError):
        interval_count_int = None
    cancel_next = 1 if obj.get("cancel_at_next_billing_date") else 0
    next_billing_date = str(obj.get("next_billing_date") or "").strip() or None
    cancelled_at = str(obj.get("cancelled_at") or "").strip() or None
    raw_json = json.dumps(obj, sort_keys=True)
    existing = db.execute(
        "SELECT created_at, product_name, customer_email, customer_name FROM subscriptions WHERE subscription_id=?",
        (subscription_id,),
    ).fetchone()
    created_at = existing["created_at"] if existing else now
    if existing:
        product_name = product_name or existing["product_name"]
        customer_email = customer_email or existing["customer_email"] or ""
        customer_name = customer_name or existing["customer_name"] or ""
    db.execute(
        """INSERT OR REPLACE INTO subscriptions (
            subscription_id, status, product_id, product_name, customer_id,
            customer_email, customer_name, currency, recurring_pre_tax_amount,
            interval, interval_count, cancel_at_next_billing_date,
            next_billing_date, cancelled_at, raw_json, created_at, updated_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            subscription_id, status, product_id, product_name, customer_id or None,
            customer_email or None, customer_name or None, currency, amount_int,
            interval, interval_count_int, cancel_next, next_billing_date,
            cancelled_at, raw_json, created_at, now,
        ),
    )
    return subscription_id


def _apply_checkout_from_dodo(db: sqlite3.Connection, obj: Mapping[str, Any], now: float) -> dict[str, Any]:
    session_id = str(obj.get("id") or obj.get("session_id") or "").strip()
    if not session_id:
        return {}
    payment_id = str(obj.get("payment_id") or "").strip() or None
    payment_status = str(obj.get("payment_status") or "").strip().lower()
    email = str(obj.get("customer_email") or "").strip() or None
    name = str(obj.get("customer_name") or "").strip() or None
    status = payment_status or "pending"
    existing = db.execute("SELECT * FROM checkout_sessions WHERE session_id=?", (session_id,)).fetchone()
    if existing:
        db.execute(
            """UPDATE checkout_sessions
               SET status=?, payment_id=COALESCE(?, payment_id),
                   customer_email=COALESCE(?, customer_email),
                   customer_name=COALESCE(?, customer_name),
                   raw_json=?, updated_at=?
               WHERE session_id=?""",
            (status, payment_id, email, name, json.dumps(obj, sort_keys=True), now, session_id),
        )
    else:
        db.execute(
            """INSERT INTO checkout_sessions (
                session_id, product_id, quantity, customer_email, customer_name,
                source, return_url, checkout_url, status, payment_id,
                subscription_id, customer_id, raw_json, created_at, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                session_id, "", 1, email, name, "dodo_sync", "", "",
                status, payment_id, None, None, json.dumps(obj, sort_keys=True), now, now,
            ),
        )
    return {"session_id": session_id, "payment_id": payment_id, "status": status}


def _row_to_subscription(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "subscription_id": row["subscription_id"],
        "status": row["status"],
        "product_id": row["product_id"],
        "product_name": row["product_name"],
        "customer_id": row["customer_id"],
        "customer_email": row["customer_email"],
        "customer_name": row["customer_name"],
        "currency": row["currency"],
        "recurring_pre_tax_amount": row["recurring_pre_tax_amount"],
        "interval": row["interval"],
        "interval_count": row["interval_count"],
        "cancel_at_next_billing_date": bool(row["cancel_at_next_billing_date"]),
        "next_billing_date": row["next_billing_date"],
        "cancelled_at": row["cancelled_at"],
        "updated_at": row["updated_at"],
        "test_mode": True,
    }


def _row_to_payment(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "payment_id": row["payment_id"],
        "status": row["status"],
        "total_amount": row["total_amount"],
        "currency": row["currency"],
        "customer_id": row["customer_id"],
        "customer_email": row["customer_email"],
        "customer_name": row["customer_name"],
        "subscription_id": row["subscription_id"],
        "product_id": row["product_id"],
        "invoice_id": row["invoice_id"],
        "invoice_url": row["invoice_url"],
        "payment_method": row["payment_method"],
        "error_code": row["error_code"],
        "error_message": row["error_message"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "test_mode": True,
    }


def _row_to_session(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "session_id": row["session_id"],
        "product_id": row["product_id"],
        "quantity": row["quantity"],
        "customer_email": row["customer_email"],
        "customer_name": row["customer_name"],
        "source": row["source"],
        "checkout_url": row["checkout_url"],
        "status": row["status"],
        "payment_id": row["payment_id"],
        "subscription_id": row["subscription_id"],
        "customer_id": row["customer_id"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "test_mode": True,
    }


def status_snapshot() -> dict[str, Any]:
    cfg = read_settings()
    with closing(_connect_db()) as db:
        subs = [
            _row_to_subscription(r)
            for r in db.execute("SELECT * FROM subscriptions ORDER BY updated_at DESC LIMIT 20")
        ]
        payments = [
            _row_to_payment(r)
            for r in db.execute("SELECT * FROM payments ORDER BY updated_at DESC LIMIT 30")
        ]
        sessions = [
            _row_to_session(r)
            for r in db.execute("SELECT * FROM checkout_sessions ORDER BY updated_at DESC LIMIT 20")
        ]
        webhooks = [
            {
                "webhook_id": r["webhook_id"],
                "event_type": r["event_type"],
                "event_timestamp": r["event_timestamp"],
                "object_id": r["object_id"],
                "summary": r["summary"],
                "received_at": r["received_at"],
            }
            for r in db.execute("SELECT * FROM webhook_events ORDER BY received_at DESC LIMIT 25")
        ]
    active_sub = next((s for s in subs if s["status"] in {"active", "trialing"}), None)
    attention_sub = active_sub or next(
        (s for s in subs if s["status"] in {"on_hold", "paused", "past_due", "pending"}),
        None,
    )
    customer_id = (
        (attention_sub or {}).get("customer_id")
        or next((p.get("customer_id") for p in payments if p.get("customer_id")), None)
        or next((c.get("customer_id") for c in sessions if c.get("customer_id")), None)
    )
    return {
        **public_config(cfg),
        "has_active_subscription": active_sub is not None,
        "active_subscription": active_sub,
        "latest_subscription": attention_sub or (subs[0] if subs else None),
        "customer_id": customer_id,
        "subscriptions": subs,
        "payments": payments,
        "checkout_sessions": sessions,
        "webhook_events": webhooks,
    }


async def _dodo_request(
    method: str,
    path: str,
    *,
    api_key: str,
    json_body: dict[str, Any] | None = None,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    validated_key = _validate_test_api_key(api_key)
    if not validated_key:
        raise HTTPException(409, "Save your Dodo Payments Test API key first.")
    if not path.startswith("/"):
        raise ValueError("Dodo API path must be relative")
    url = f"{DODO_TEST_BASE_URL}{path}"
    headers = {
        "Authorization": f"Bearer {validated_key}",
        "Accept": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=False, trust_env=False) as client:
            response = await client.request(method, url, headers=headers, json=json_body, params=params)
    except httpx.HTTPError as exc:
        raise HTTPException(502, "Could not reach Dodo Payments test API (test.dodopayments.com).") from exc

    if response.status_code in (401, 403):
        raise HTTPException(
            401,
            "Dodo Payments test API rejected this key. Ensure it is a valid Test Mode API key.",
        )

    parsed: Any = None
    try:
        parsed = response.json() if response.content else {}
    except ValueError:
        parsed = None

    if response.status_code >= 500:
        raise HTTPException(502, f"Dodo Payments test API returned HTTP {response.status_code}.")

    if response.status_code >= 400:
        detail = ""
        if isinstance(parsed, dict):
            detail = str(
                parsed.get("message")
                or parsed.get("detail")
                or parsed.get("error")
                or ""
            ).strip()
        if not detail:
            detail = (response.text or "").strip().replace("\n", " ")[:300]
        status_out = 404 if response.status_code == 404 else 422 if response.status_code in (400, 422) else 502
        raise HTTPException(status_out, detail or f"Dodo Payments test API error (HTTP {response.status_code}).")

    if not isinstance(parsed, dict):
        raise HTTPException(502, "Dodo Payments test API returned an unexpected response.")
    return parsed


def verify_and_parse_webhook(
    raw_body: bytes,
    headers: Mapping[str, str],
    secret: str,
    *,
    now: float | None = None,
    tolerance_seconds: int = WEBHOOK_TOLERANCE_SECONDS,
) -> dict[str, Any]:
    """Verify Standard Webhooks HMAC-SHA256 signature and parse event JSON."""
    lowered = {str(k).lower(): str(v) for k, v in headers.items()}
    msg_id = (lowered.get("webhook-id") or "").strip()
    msg_ts = (lowered.get("webhook-timestamp") or "").strip()
    sig_header = (lowered.get("webhook-signature") or "").strip()
    if not msg_id or not msg_ts or not sig_header:
        raise HTTPException(401, "Missing Standard Webhooks signature headers.")
    try:
        ts_int = int(msg_ts)
    except ValueError as exc:
        raise HTTPException(401, "Invalid webhook timestamp header.") from exc

    current_time = time.time() if now is None else now
    if abs(current_time - ts_int) > tolerance_seconds:
        raise HTTPException(401, "Webhook timestamp outside allowed tolerance window.")

    try:
        secret_bytes = _decode_webhook_secret(secret)
    except ValueError as exc:
        raise HTTPException(409, "Configured Dodo webhook signing secret is invalid.") from exc

    signed_payload = f"{msg_id}.{msg_ts}.".encode("utf-8") + raw_body
    expected_b64 = base64.b64encode(hmac.new(secret_bytes, signed_payload, hashlib.sha256).digest()).decode("ascii")

    matched = False
    for token in sig_header.split():
        parts = token.split(",", 1)
        if len(parts) == 2 and parts[0] == "v1" and hmac.compare_digest(expected_b64, parts[1]):
            matched = True
            break
    if not matched:
        raise HTTPException(401, "Invalid webhook signature.")

    try:
        event = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise HTTPException(400, "Webhook payload is not valid JSON.") from exc
    if not isinstance(event, dict) or not event.get("type") or not isinstance(event.get("data"), dict):
        raise HTTPException(400, "Webhook payload missing event type or data object.")
    return {
        "webhook_id": msg_id,
        "timestamp": ts_int,
        "event": event,
    }


def apply_verified_webhook(
    webhook_id: str,
    event_timestamp: int,
    event: dict[str, Any],
    *,
    now: float | None = None,
) -> dict[str, Any]:
    """Idempotently persist a verified Dodo webhook event into the local SQLite store."""
    event_type = str(event.get("type") or "").strip()
    data = event.get("data") if isinstance(event.get("data"), dict) else {}
    ts_now = time.time() if now is None else now

    object_id = str(
        data.get("payment_id")
        or data.get("subscription_id")
        or data.get("refund_id")
        or data.get("id")
        or ""
    ).strip() or None
    summary = event_type
    if object_id:
        summary = f"{event_type} ({object_id})"

    with closing(_connect_db()) as db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT webhook_id FROM webhook_events WHERE webhook_id=?",
            (webhook_id,),
        ).fetchone()
        if existing:
            db.commit()
            return {"received": True, "duplicate": True, "webhook_id": webhook_id, "event_type": event_type}

        if event_type.startswith("payment.") or data.get("payment_id"):
            _upsert_payment_from_dodo(db, data, ts_now)
        if event_type.startswith("subscription.") or (
            data.get("subscription_id") and not event_type.startswith("payment.")
        ):
            _upsert_subscription_from_dodo(db, data, ts_now)

        db.execute(
            """INSERT INTO webhook_events (
                webhook_id, event_type, event_timestamp, object_id, summary, payload_json, received_at
            ) VALUES (?,?,?,?,?,?,?)""",
            (
                webhook_id,
                event_type,
                event_timestamp,
                object_id,
                summary,
                json.dumps(event, sort_keys=True),
                ts_now,
            ),
        )
        db.commit()
    return {"received": True, "duplicate": False, "webhook_id": webhook_id, "event_type": event_type}


def _sanitize_metadata(source: str, extra: dict[str, str | int | float | bool] | None) -> dict[str, Any]:
    cleaned_source = re.sub(r"[^A-Za-z0-9_.:-]", "", (source or "").strip())[:64] or "billing_tab"
    meta: dict[str, Any] = {
        "app": "clipn",
        "environment": DODO_ENVIRONMENT,
        "source": cleaned_source,
    }
    if isinstance(extra, dict):
        for k, v in list(extra.items())[:20]:
            key = re.sub(r"[^A-Za-z0-9_.-]", "_", str(k).strip())[:40]
            if not key or key in {"app", "environment"}:
                continue
            if isinstance(v, (bool, int, float)):
                meta[key] = v
            else:
                meta[key] = str(v)[:500]
    return meta


@router.get("/config")
def get_config(request: Request):
    require_local_request(request)
    return public_config(read_settings())


@router.put("/config")
def put_config(body: DodoConfigRequest, request: Request):
    require_local_request(request)
    if body.environment != DODO_ENVIRONMENT:
        raise HTTPException(
            422,
            "Only Dodo Payments test mode (test_mode) is supported in this project.",
        )
    prior = read_settings()
    if body.api_key is None:
        api_key = prior["api_key"]
    elif body.api_key == "":
        api_key = ""
    else:
        api_key = _validate_test_api_key(body.api_key)

    if body.webhook_secret is None:
        webhook_secret = prior["webhook_secret"]
    elif body.webhook_secret == "":
        webhook_secret = ""
    else:
        webhook_secret = _validate_webhook_secret(body.webhook_secret)

    return_url = _validate_return_url(body.return_url)
    email = _validate_email(body.default_customer_email)
    name = (body.default_customer_name or "").strip()[:200]
    if _has_control_chars(name):
        raise HTTPException(422, "Customer name contains invalid characters.")

    custom_products = (
        _normalize_custom_products(body.custom_products)
        if body.custom_products is not None
        else prior["custom_products"]
    )
    next_cfg = {
        "api_key": api_key,
        "webhook_secret": webhook_secret,
        "return_url": return_url,
        "default_customer_email": email,
        "default_customer_name": name,
        "custom_products": custom_products,
        "ultra_product_id": prior.get("ultra_product_id", "") if api_key == prior.get("api_key") else "",
        "ultra_product_key_hash": prior.get("ultra_product_key_hash", "") if api_key == prior.get("api_key") else "",
    }
    write_settings(next_cfg)
    return public_config(next_cfg)


@router.post("/check")
async def check_connection(request: Request):
    require_local_request(request)
    cfg = read_settings()
    if not cfg["api_key"]:
        return {
            "ok": False,
            "reachable": False,
            "test_mode": True,
            "environment": DODO_ENVIRONMENT,
            "base_url": DODO_TEST_BASE_URL,
            "product_count": 0,
            "message": "Save a Dodo Payments Test Mode API key first.",
        }
    data = await _dodo_request(
        "GET",
        "/products",
        api_key=cfg["api_key"],
        params={"page_size": 10, "archived": "false"},
    )
    items = data.get("items") if isinstance(data.get("items"), list) else []
    return {
        "ok": True,
        "reachable": True,
        "test_mode": True,
        "environment": DODO_ENVIRONMENT,
        "base_url": DODO_TEST_BASE_URL,
        "product_count": len(items),
        "message": f"Connected to Dodo Payments Test API ({len(items)} active test product(s) found).",
    }


@router.get("/products")
async def list_products(request: Request):
    require_local_request(request)
    cfg = read_settings()
    remote_items: list[dict[str, Any]] = []
    error_message = ""
    if cfg["api_key"]:
        try:
            data = await _dodo_request(
                "GET",
                "/products",
                api_key=cfg["api_key"],
                params={"page_size": 50, "archived": "false"},
            )
            for item in data.get("items") or []:
                if not isinstance(item, dict) or not item.get("product_id"):
                    continue
                price_detail = item.get("price_detail") if isinstance(item.get("price_detail"), dict) else {}
                currency = str(item.get("currency") or price_detail.get("currency") or "USD").upper()
                price = item.get("price") if item.get("price") is not None else price_detail.get("price")
                remote_items.append({
                    "product_id": str(item["product_id"]),
                    "name": str(item.get("name") or item["product_id"]),
                    "description": str(item.get("description") or ""),
                    "is_recurring": bool(item.get("is_recurring")),
                    "kind": "subscription" if item.get("is_recurring") else "one_time",
                    "price": price,
                    "currency": currency,
                    "tax_inclusive": bool(item.get("tax_inclusive", price_detail.get("tax_inclusive", False))),
                    "source": "dodo_test_api",
                })
        except HTTPException as exc:
            error_message = str(exc.detail)
    remote_ids = {item["product_id"] for item in remote_items}
    pinned = [
        {
            "product_id": item["product_id"],
            "name": item["name"],
            "description": item["description"],
            "is_recurring": item["kind"] == "subscription",
            "kind": item["kind"],
            "price": None,
            "currency": "",
            "price_label": item["price_label"],
            "source": "pinned",
        }
        for item in cfg["custom_products"]
        if item["product_id"] not in remote_ids
    ]
    return {
        "test_mode": True,
        "environment": DODO_ENVIRONMENT,
        "configured": bool(cfg["api_key"]),
        "products": remote_items + pinned,
        "error": error_message or None,
    }


@router.get("/status")
def get_status(request: Request):
    require_local_request(request)
    return status_snapshot()


async def _create_checkout_session(
    *,
    cfg: dict[str, Any],
    product_id: str,
    quantity: int = 1,
    customer_email: str = "",
    customer_name: str = "",
    return_url: str = "",
    source: str = "billing_tab",
    allowed_payment_method_types: list[str] | None = None,
    metadata: dict[str, str | int | float | bool] | None = None,
) -> dict[str, Any]:
    if not cfg["api_key"]:
        raise HTTPException(
            409,
            "Add your DODO_PAYMENTS_API_KEY (test mode) in .env or Settings to enable Dodo test checkout.",
        )

    ret_url = _validate_return_url(return_url or cfg["return_url"])
    email = _validate_email(customer_email or cfg["default_customer_email"])
    name = (customer_name or cfg["default_customer_name"] or "").strip()[:200]
    if _has_control_chars(name):
        raise HTTPException(422, "Customer name contains invalid characters.")

    payload: dict[str, Any] = {
        "product_cart": [{"product_id": product_id, "quantity": quantity}],
        "return_url": ret_url,
        "metadata": _sanitize_metadata(source, metadata),
    }
    if email:
        customer: dict[str, str] = {"email": email}
        if name:
            customer["name"] = name
        payload["customer"] = customer
    if allowed_payment_method_types:
        methods = [
            m.strip().lower()
            for m in allowed_payment_method_types
            if _PAYMENT_METHOD_RE.match(m.strip().lower())
        ]
        if methods:
            payload["allowed_payment_method_types"] = methods

    res = await _dodo_request("POST", "/checkouts", api_key=cfg["api_key"], json_body=payload)
    session_id = str(res.get("session_id") or "").strip()
    checkout_url = str(res.get("checkout_url") or "").strip()
    if not session_id or not checkout_url:
        raise HTTPException(502, "Dodo Payments test API did not return a checkout session URL.")

    now = time.time()
    with closing(_connect_db()) as db:
        db.execute(
            """INSERT OR REPLACE INTO checkout_sessions (
                session_id, product_id, quantity, customer_email, customer_name,
                source, return_url, checkout_url, status, payment_id,
                subscription_id, customer_id, raw_json, created_at, updated_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                session_id, product_id, quantity, email or None, name or None,
                payload["metadata"]["source"], ret_url, checkout_url, "created",
                None, None, None, json.dumps(res, sort_keys=True), now, now,
            ),
        )
        db.commit()

    return {
        "session_id": session_id,
        "checkout_url": checkout_url,
        "product_id": product_id,
        "test_mode": True,
        "environment": DODO_ENVIRONMENT,
    }


def _cache_ultra_product_id(product_id: str, api_key: str) -> None:
    with _settings_lock:
        cfg = read_settings()
        cfg["ultra_product_id"] = product_id
        cfg["ultra_product_key_hash"] = _key_hash(api_key) if product_id else ""
        write_settings(cfg)


async def ensure_ultra_product_id(api_key: str, *, force_refresh: bool = False) -> str:
    """Find an existing Clipn Ultra test product in Dodo or create it automatically."""
    env_override = os.environ.get("DODO_ULTRA_PRODUCT_ID", "").strip()
    if env_override:
        if not _ID_RE.match(env_override):
            raise HTTPException(422, "DODO_ULTRA_PRODUCT_ID in environment is invalid.")
        return env_override

    async with _get_ultra_lock():
        cfg = read_settings()
        expected_hash = _key_hash(api_key)
        if not force_refresh and cfg.get("ultra_product_id") and cfg.get("ultra_product_key_hash") == expected_hash:
            return cfg["ultra_product_id"]

        listed = await _dodo_request(
            "GET",
            "/products",
            api_key=api_key,
            params={"page_size": 50, "archived": "false"},
        )
        items = listed.get("items") if isinstance(listed.get("items"), list) else []
        for item in items:
            if not isinstance(item, dict) or not item.get("product_id"):
                continue
            meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            name_lower = str(item.get("name") or "").strip().lower()
            is_ultra = (meta.get("plan") == "ultra") or ("ultra" in name_lower)
            if is_ultra and item.get("is_recurring", True):
                pid = str(item["product_id"]).strip()
                _cache_ultra_product_id(pid, api_key)
                return pid

        created = await _dodo_request(
            "POST",
            "/products",
            api_key=api_key,
            json_body={
                "name": ULTRA_PLAN_NAME,
                "description": ULTRA_PLAN_DESCRIPTION,
                "tax_category": "saas",
                "metadata": {
                    "app": "clipn",
                    "plan": "ultra",
                    "environment": DODO_ENVIRONMENT,
                },
                "price": {
                    "type": "recurring_price",
                    "currency": ULTRA_PLAN_CURRENCY,
                    "price": ULTRA_PLAN_PRICE_CENTS,
                    "discount_bps": 0,
                    "tax_inclusive": False,
                    "purchasing_power_parity": False,
                    "payment_frequency_count": 1,
                    "payment_frequency_interval": "Month",
                    "subscription_period_count": 20,
                    "subscription_period_interval": "Year",
                },
            },
        )
        pid = str(created.get("product_id") or "").strip()
        if not pid:
            raise HTTPException(502, "Dodo Payments test API did not return a product ID for Clipn Ultra.")
        _cache_ultra_product_id(pid, api_key)
        return pid


@router.get("/ultra-plan")
def get_ultra_plan(request: Request):
    require_local_request(request)
    snap = status_snapshot()
    cfg = read_settings()
    return {
        "plan": "ultra",
        "name": ULTRA_PLAN_NAME,
        "description": ULTRA_PLAN_DESCRIPTION,
        "price_cents": ULTRA_PLAN_PRICE_CENTS,
        "currency": ULTRA_PLAN_CURRENCY,
        "interval": ULTRA_PLAN_INTERVAL,
        "test_mode": True,
        "environment": DODO_ENVIRONMENT,
        "checkout_ready": bool(snap["configured"]),
        "product_id": cfg.get("ultra_product_id") or None,
        "has_active_ultra": bool(snap["has_active_subscription"]),
        "active_subscription": snap["active_subscription"],
        "latest_subscription": snap["latest_subscription"],
    }


@router.post("/ultra-checkout")
async def create_ultra_checkout(request: Request, body: UltraCheckoutRequest | None = None):
    require_local_request(request)
    cfg = read_settings()
    if not cfg["api_key"]:
        raise HTTPException(
            409,
            "Add your DODO_PAYMENTS_API_KEY (test mode) in .env or Settings to enable Ultra checkout.",
        )
    req = body or UltraCheckoutRequest()
    product_id = await ensure_ultra_product_id(cfg["api_key"])
    try:
        result = await _create_checkout_session(
            cfg=cfg,
            product_id=product_id,
            quantity=1,
            customer_email=req.customer_email,
            customer_name=req.customer_name,
            return_url=req.return_url,
            source=req.source,
            metadata={"plan": "ultra"},
        )
    except HTTPException as exc:
        if exc.status_code == 404 and not os.environ.get("DODO_ULTRA_PRODUCT_ID", "").strip():
            _cache_ultra_product_id("", cfg["api_key"])
            product_id = await ensure_ultra_product_id(cfg["api_key"], force_refresh=True)
            result = await _create_checkout_session(
                cfg=cfg,
                product_id=product_id,
                quantity=1,
                customer_email=req.customer_email,
                customer_name=req.customer_name,
                return_url=req.return_url,
                source=req.source,
                metadata={"plan": "ultra"},
            )
        else:
            raise
    result["plan"] = "ultra"
    return result


@router.post("/checkout")
async def create_checkout(body: CheckoutCreateRequest, request: Request):
    require_local_request(request)
    cfg = read_settings()
    return await _create_checkout_session(
        cfg=cfg,
        product_id=body.product_id,
        quantity=body.quantity,
        customer_email=body.customer_email,
        customer_name=body.customer_name,
        return_url=body.return_url,
        source=body.source,
        allowed_payment_method_types=body.allowed_payment_method_types,
        metadata=body.metadata,
    )


@router.post("/sync")
async def sync_from_dodo(request: Request, body: SyncRequest | None = None):
    require_local_request(request)
    cfg = read_settings()
    if not cfg["api_key"]:
        raise HTTPException(409, "Save your Dodo Payments Test API key first.")

    req = body or SyncRequest()
    now = time.time()
    seen_payments: set[str] = set()
    seen_subs: set[str] = set()
    discovered_payment_id: str | None = None
    discovered_sub_id: str | None = None

    with closing(_connect_db()) as db:
        if req.session_id:
            if not _ID_RE.match(req.session_id):
                raise HTTPException(422, "Invalid checkout session ID.")
            session_obj = await _dodo_request("GET", f"/checkouts/{req.session_id}", api_key=cfg["api_key"])
            applied = _apply_checkout_from_dodo(db, session_obj, now)
            discovered_payment_id = applied.get("payment_id")

        target_payment_id = req.payment_id or discovered_payment_id
        if target_payment_id:
            if not _ID_RE.match(target_payment_id):
                raise HTTPException(422, "Invalid payment ID.")
            payment_obj = await _dodo_request("GET", f"/payments/{target_payment_id}", api_key=cfg["api_key"])
            _upsert_payment_from_dodo(db, payment_obj, now)
            seen_payments.add(target_payment_id)
            if payment_obj.get("subscription_id"):
                discovered_sub_id = str(payment_obj["subscription_id"]).strip()

        target_sub_id = req.subscription_id or discovered_sub_id
        if target_sub_id:
            if not _ID_RE.match(target_sub_id):
                raise HTTPException(422, "Invalid subscription ID.")
            sub_obj = await _dodo_request("GET", f"/subscriptions/{target_sub_id}", api_key=cfg["api_key"])
            _upsert_subscription_from_dodo(db, sub_obj, now)
            seen_subs.add(target_sub_id)

        if req.include_lists:
            payments_data = await _dodo_request(
                "GET", "/payments", api_key=cfg["api_key"], params={"page_size": 20}
            )
            for item in payments_data.get("items") or []:
                if isinstance(item, dict) and item.get("payment_id") not in seen_payments:
                    _upsert_payment_from_dodo(db, item, now)

            subs_data = await _dodo_request(
                "GET", "/subscriptions", api_key=cfg["api_key"], params={"page_size": 20}
            )
            for item in subs_data.get("items") or []:
                if isinstance(item, dict) and item.get("subscription_id") not in seen_subs:
                    _upsert_subscription_from_dodo(db, item, now)

        db.commit()

    return status_snapshot()


@router.post("/portal")
async def create_customer_portal(request: Request, body: PortalRequest | None = None):
    require_local_request(request)
    cfg = read_settings()
    if not cfg["api_key"]:
        raise HTTPException(409, "Save your Dodo Payments Test API key first.")

    req = body or PortalRequest()
    snap = status_snapshot()
    customer_id = (req.customer_id or snap.get("customer_id") or "").strip()
    if not customer_id:
        raise HTTPException(
            409,
            "No Dodo test customer ID found yet. Complete or sync a test payment/subscription first.",
        )
    if not _ID_RE.match(customer_id):
        raise HTTPException(422, "Invalid Dodo customer ID.")

    ret_url = _validate_return_url(req.return_url or cfg["return_url"])
    res = await _dodo_request(
        "POST",
        f"/customers/{customer_id}/customer-portal/session",
        api_key=cfg["api_key"],
        params={"return_url": ret_url},
    )
    link = str(res.get("link") or "").strip()
    if not link:
        raise HTTPException(502, "Dodo Payments did not return a customer portal link.")
    return {
        "portal_url": link,
        "customer_id": customer_id,
        "test_mode": True,
        "environment": DODO_ENVIRONMENT,
    }


@router.post("/subscriptions/{subscription_id}/cancel")
async def cancel_subscription(
    subscription_id: str,
    request: Request,
    body: CancelSubscriptionRequest | None = None,
):
    require_local_request(request)
    if not _ID_RE.match(subscription_id):
        raise HTTPException(422, "Invalid subscription ID.")
    cfg = read_settings()
    if not cfg["api_key"]:
        raise HTTPException(409, "Save your Dodo Payments Test API key first.")

    req = body or CancelSubscriptionRequest()
    patch_body: dict[str, Any] = {
        "status": "cancelled",
        "cancel_at_next_billing_date": req.cancel_at_next_billing_date,
    }
    if req.cancel_reason:
        patch_body["cancel_reason"] = req.cancel_reason
    if req.cancellation_comment:
        patch_body["cancellation_comment"] = req.cancellation_comment

    updated = await _dodo_request(
        "PATCH",
        f"/subscriptions/{subscription_id}",
        api_key=cfg["api_key"],
        json_body=patch_body,
    )
    if not updated.get("subscription_id"):
        updated = await _dodo_request("GET", f"/subscriptions/{subscription_id}", api_key=cfg["api_key"])
    now = time.time()
    with closing(_connect_db()) as db:
        _upsert_subscription_from_dodo(db, updated, now)
        db.commit()
    return status_snapshot()


@router.post("/webhook")
async def dodo_webhook(request: Request):
    """Receive and cryptographically verify Dodo Payments Standard Webhooks."""
    cfg = read_settings()
    secret = cfg.get("webhook_secret") or ""
    if not secret:
        raise HTTPException(409, "Dodo Payments webhook signing secret is not configured.")
    raw_body = await request.body()
    verified = verify_and_parse_webhook(raw_body, request.headers, secret)
    return apply_verified_webhook(
        verified["webhook_id"],
        verified["timestamp"],
        verified["event"],
    )
