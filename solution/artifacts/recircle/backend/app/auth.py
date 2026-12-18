"""Demo login for the ReCircle AI proof of concept.

One account per D1 stakeholder group. Passwords are HARDCODED for the
hackathon demo and are listed in docs/DEMO_LOGINS.md. This is not a
production identity system: there is no lockout, password reset or SSO.
In production, sign-in would use the retailer's enterprise identity
provider and role-based access control.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time

from fastapi import HTTPException, Request

SECRET = os.getenv("AUTH_SECRET", "recircle-demo-secret-change-me").encode()
TOKEN_TTL_SECONDS = 8 * 3600

ALL_CHECKPOINTS = ["HC-CONDITION", "HC-SAFETY", "HC-DISPOSITION", "HC-DISPUTE"]

# Which checkpoints each role may decide (D3 "Who does what").
CHECKPOINT_RIGHTS: dict[str, list[str]] = {
    "returns_assessor": ["HC-CONDITION"],
    "quality": ["HC-CONDITION"],
    "returns_operations": ["HC-CONDITION", "HC-DISPOSITION"],
    "product_safety": ["HC-SAFETY"],
    "merchandising": ["HC-DISPOSITION"],
    "customer_service": ["HC-DISPUTE"],
    "admin": ALL_CHECKPOINTS,
}

CREATE_RETURN_ROLES = {"store_associate", "returns_operations", "returns_assessor", "customer", "admin"}

# username, password (demo only), name, role, D1 stakeholder group, what they do, landing page
DEMO_USERS: list[dict] = [
    {"username": "leadership", "password": "Lead@2026", "name": "Ananya Rao", "role": "leadership",
     "stakeholder": "Leadership (sponsor)", "description": "Views success measures and case outcomes. Read-only.", "home": "/insights"},
    {"username": "ops.lead", "password": "Ops@2026", "name": "Vikram Menon", "role": "returns_operations",
     "stakeholder": "Returns operations", "description": "Owns the case workflow; validates condition and approves routine disposition.", "home": "/review"},
    {"username": "store.associate", "password": "Store@2026", "name": "Meera Pillai", "role": "store_associate",
     "stakeholder": "Store teams", "description": "Registers returns at the store desk and captures evidence.", "home": "/returns/new", "store_id": None},
    {"username": "assessor", "password": "Assess@2026", "name": "Priya Nair", "role": "returns_assessor",
     "stakeholder": "Returns centres", "description": "Trained assessor; validates condition (HC-CONDITION).", "home": "/review"},
    {"username": "quality", "password": "Quality@2026", "name": "Arjun Shah", "role": "quality",
     "stakeholder": "Quality", "description": "Validates condition standards and assessor agreement (HC-CONDITION).", "home": "/review"},
    {"username": "safety", "password": "Safety@2026", "name": "Sneha Kulkarni", "role": "product_safety",
     "stakeholder": "Product safety", "description": "Performs mandatory physical, functional and hygiene checks (HC-SAFETY).", "home": "/review"},
    {"username": "merch", "password": "Merch@2026", "name": "Kavya Iyer", "role": "merchandising",
     "stakeholder": "Merchandising", "description": "Approves final disposition and exceptional commercial decisions (HC-DISPOSITION).", "home": "/review"},
    {"username": "care", "password": "Care@2026", "name": "Rahul Verma", "role": "customer_service",
     "stakeholder": "Customer service", "description": "Handles disputes and explains refund decisions (HC-DISPUTE).", "home": "/review"},
    {"username": "customer", "password": "Customer@2026", "name": "Kabir Das", "role": "customer",
     "stakeholder": "Customers", "description": "Tracks own returns, sees evidence and refund status, can dispute.", "home": "/my-returns", "customer_id": "CUS-00032"},
    {"username": "supplier", "password": "Supplier@2026", "name": "Ludhiana Outerwear Pvt Ltd", "role": "supplier",
     "stakeholder": "Suppliers / vendors", "description": "Views supplier-return evidence. Read-only.", "home": "/returns"},
    {"username": "admin", "password": "Admin@2026", "name": "Platform Admin", "role": "admin",
     "stakeholder": "AI platform / IT", "description": "Maintains agents, data and demo resets; can act on every checkpoint.", "home": "/"},
]

_BY_USERNAME = {u["username"]: u for u in DEMO_USERS}


def public_user(u: dict) -> dict:
    role = u["role"]
    return {
        "username": u["username"],
        "name": u["name"],
        "role": role,
        "stakeholder": u["stakeholder"],
        "can_decide": CHECKPOINT_RIGHTS.get(role, []),
        "can_create_returns": role in CREATE_RETURN_ROLES,
        "home": u["home"],
        "customer_id": u.get("customer_id"),
        "store_id": u.get("store_id"),
    }


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: str) -> str:
    return _b64(hmac.new(SECRET, payload.encode(), hashlib.sha256).digest())


def issue_token(username: str) -> tuple[str, int]:
    exp = int(time.time()) + TOKEN_TTL_SECONDS
    payload = _b64(json.dumps({"sub": username, "exp": exp}).encode())
    return f"{payload}.{_sign(payload)}", exp


def verify_token(token: str) -> dict | None:
    try:
        payload, sig = token.split(".", 1)
        if not hmac.compare_digest(sig, _sign(payload)):
            return None
        data = json.loads(_unb64(payload))
        if data["exp"] < time.time():
            return None
        return _BY_USERNAME.get(data["sub"])
    except Exception:  # noqa: BLE001 - any malformed token is simply invalid
        return None


def authenticate(username: str, password: str) -> dict | None:
    u = _BY_USERNAME.get((username or "").strip().lower())
    if u and hmac.compare_digest(u["password"], password or ""):
        return u
    return None


def current_user(request: Request) -> dict | None:
    """Return the signed-in user, or None when no token was sent.

    An invalid or expired token is a 401; a missing token is allowed so
    scripts and the smoke test keep working.
    """
    header = request.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else request.query_params.get("token")
    if not token:
        return None
    user = verify_token(token)
    if user is None:
        raise HTTPException(401, "Session expired or invalid. Sign in again.")
    return user


def require_checkpoint(user: dict, checkpoint: str) -> None:
    if checkpoint not in CHECKPOINT_RIGHTS.get(user["role"], []):
        raise HTTPException(403, f"{user['name']} ({user['stakeholder']}) is not authorised to decide {checkpoint}")
