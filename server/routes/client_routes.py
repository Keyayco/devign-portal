# ============================================================
# routes/client_routes.py
# GET  /api/clients   (agency only)
# POST /api/clients   (agency only)
# ============================================================
import bcrypt
from flask import Blueprint, request, jsonify

from db   import db_conn
from auth import auth_required, agency_only

client_bp = Blueprint("clients", __name__)


@client_bp.route("/api/clients", methods=["GET"])
@auth_required
@agency_only
def list_clients():
    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, name, email, created_at
            FROM users
            WHERE role = 'client'
            ORDER BY name
        """)
        rows = cur.fetchall()

    result = []
    for r in rows:
        row = dict(r)
        if hasattr(row.get("created_at"), "isoformat"):
            row["created_at"] = row["created_at"].isoformat()
        result.append(row)

    return jsonify(result)


@client_bp.route("/api/clients", methods=["POST"])
@auth_required
@agency_only
def create_client():
    data     = request.get_json(silent=True) or {}
    name     = (data.get("name")     or "").strip()
    email    = (data.get("email")    or "").strip().lower()
    password = (data.get("password") or "")

    if not name or not email or not password:
        return jsonify({"error": "name, email, and password required"}), 400

    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    with db_conn() as conn:
        cur = conn.cursor()

        # Unique email check
        cur.execute("SELECT id FROM users WHERE email = %s", (email,))
        if cur.fetchone():
            return jsonify({"error": "Email already in use"}), 409

        cur.execute(
            "INSERT INTO users (name, email, password, role) VALUES (%s,%s,%s,%s) RETURNING id",
            (name, email, pw_hash, "client")
        )
        new_id = cur.fetchone()["id"]
        conn.commit()

    return jsonify({"id": new_id, "ok": True}), 201
