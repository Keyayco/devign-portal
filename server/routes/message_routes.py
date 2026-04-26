# ============================================================
# routes/message_routes.py
# GET  /api/projects/<id>/threads
# POST /api/threads
# GET  /api/threads/<id>/messages
# POST /api/threads/<id>/messages
# ============================================================
from flask import Blueprint, request, jsonify

from db   import db_conn
from auth import auth_required, agency_only

message_bp = Blueprint("messages", __name__)


def _check_project_access(cur, project_id):
    """
    Fetch project row and enforce client isolation.
    Returns (project_dict, error_response_or_None).
    """
    cur.execute("SELECT * FROM projects WHERE id = %s", (project_id,))
    project = cur.fetchone()

    if not project:
        return None, (jsonify({"error": "Project not found"}), 404)

    if (request.user["role"] == "client"
            and project["client_id"] != request.user["id"]):
        return None, (jsonify({"error": "Access denied"}), 403)

    return project, None


# ── GET /api/projects/<id>/threads ───────────────────────────
@message_bp.route("/api/projects/<int:project_id>/threads", methods=["GET"])
@auth_required
def list_threads(project_id):
    with db_conn() as conn:
        cur = conn.cursor()
        _, err = _check_project_access(cur, project_id)
        if err:
            return err

        cur.execute(
            "SELECT * FROM threads WHERE project_id = %s ORDER BY id",
            (project_id,)
        )
        threads = cur.fetchall()

    return jsonify([dict(t) for t in threads])


# ── POST /api/threads (agency only) ──────────────────────────
@message_bp.route("/api/threads", methods=["POST"])
@auth_required
@agency_only
def create_thread():
    data       = request.get_json(silent=True) or {}
    project_id = data.get("project_id")
    name       = (data.get("name") or "").strip()

    if not project_id or not name:
        return jsonify({"error": "project_id and name required"}), 400

    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO threads (project_id, name) VALUES (%s, %s) RETURNING id",
            (project_id, name)
        )
        new_id = cur.fetchone()["id"]
        conn.commit()

    return jsonify({"id": new_id, "ok": True}), 201


# ── GET /api/threads/<id>/messages ───────────────────────────
@message_bp.route("/api/threads/<int:thread_id>/messages", methods=["GET"])
@auth_required
def list_messages(thread_id):
    with db_conn() as conn:
        cur = conn.cursor()

        cur.execute("SELECT * FROM threads WHERE id = %s", (thread_id,))
        thread = cur.fetchone()
        if not thread:
            return jsonify({"error": "Thread not found"}), 404

        _, err = _check_project_access(cur, thread["project_id"])
        if err:
            return err

        cur.execute(
            "SELECT * FROM messages WHERE thread_id = %s ORDER BY created_at ASC",
            (thread_id,)
        )
        messages = cur.fetchall()

    # Serialise timestamps
    result = []
    for m in messages:
        row = dict(m)
        if hasattr(row.get("created_at"), "isoformat"):
            row["created_at"] = row["created_at"].isoformat()
        result.append(row)

    return jsonify(result)


# ── POST /api/threads/<id>/messages ──────────────────────────
@message_bp.route("/api/threads/<int:thread_id>/messages", methods=["POST"])
@auth_required
def send_message(thread_id):
    data = request.get_json(silent=True) or {}
    body = (data.get("body") or "").strip()

    if not body:
        return jsonify({"error": "Message body required"}), 400

    with db_conn() as conn:
        cur = conn.cursor()

        cur.execute("SELECT * FROM threads WHERE id = %s", (thread_id,))
        thread = cur.fetchone()
        if not thread:
            return jsonify({"error": "Thread not found"}), 404

        _, err = _check_project_access(cur, thread["project_id"])
        if err:
            return err

        cur.execute(
            """INSERT INTO messages
                   (thread_id, sender_id, sender_role, sender_name, body)
               VALUES (%s, %s, %s, %s, %s)
               RETURNING *""",
            (
                thread_id,
                request.user["id"],
                request.user["role"],
                request.user["name"],
                body,
            )
        )
        message = dict(cur.fetchone())
        conn.commit()

    if hasattr(message.get("created_at"), "isoformat"):
        message["created_at"] = message["created_at"].isoformat()

    return jsonify(message), 201
