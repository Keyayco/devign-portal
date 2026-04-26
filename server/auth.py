# ============================================================
# auth.py — JWT issuance + request decorators
# ============================================================
import os
import functools
from datetime import datetime, timedelta, timezone

import jwt
from flask import request, jsonify

JWT_SECRET  = os.environ.get("JWT_SECRET", "devign-secret-change-me")
JWT_ALGO    = "HS256"
JWT_EXPIRY  = timedelta(days=7)


# ── Token helpers ────────────────────────────────────────────

def create_token(user: dict) -> str:
    """Issue a signed JWT for a user row."""
    payload = {
        "id":    user["id"],
        "name":  user["name"],
        "email": user["email"],
        "role":  user["role"],
        "exp":   datetime.now(tz=timezone.utc) + JWT_EXPIRY,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGO)


def decode_token(token: str) -> dict:
    """Decode and verify a JWT; raises jwt.exceptions on failure."""
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])


# ── Decorators ───────────────────────────────────────────────

def auth_required(f):
    """Attach request.user from Bearer token; 401 if missing/invalid."""
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify({"error": "No token"}), 401
        token = header[7:]
        try:
            request.user = decode_token(token)
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401
        return f(*args, **kwargs)
    return wrapper


def agency_only(f):
    """Must be applied AFTER @auth_required. 403 for non-agency."""
    @functools.wraps(f)
    def wrapper(*args, **kwargs):
        if request.user.get("role") != "agency":
            return jsonify({"error": "Agency access only"}), 403
        return f(*args, **kwargs)
    return wrapper
