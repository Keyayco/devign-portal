# ============================================================
# routes/auth_routes.py — POST /api/login
# ============================================================
import bcrypt
from flask import Blueprint, request, jsonify

from db   import db_conn
from auth import create_token

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/api/login", methods=["POST"])
def login():
    data     = request.get_json(silent=True) or {}
    email    = (data.get("email")    or "").strip().lower()
    password = (data.get("password") or "")

    if not email or not password:
        return jsonify({"error": "Email and password required"}), 400

    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cur.fetchone()

    if not user:
        return jsonify({"error": "Invalid credentials"}), 401

    if not bcrypt.checkpw(password.encode(), user["password"].encode()):
        return jsonify({"error": "Invalid credentials"}), 401

    token = create_token(dict(user))
    return jsonify({
        "token": token,
        "user": {
            "id":   user["id"],
            "name": user["name"],
            "role": user["role"],
        },
    })
