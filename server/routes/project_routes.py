# ============================================================
# routes/project_routes.py
# GET  /api/projects
# GET  /api/projects/<id>
# PATCH /api/projects/<id>
# POST /api/projects
# PATCH /api/milestones/<id>
# POST /api/projects/<id>/timeline
# ============================================================
from flask import Blueprint, request, jsonify

from db   import db_conn
from auth import auth_required, agency_only

project_bp = Blueprint("projects", __name__)


# ── GET /api/projects ─────────────────────────────────────────
@project_bp.route("/api/projects", methods=["GET"])
@auth_required
def list_projects():
    with db_conn() as conn:
        cur = conn.cursor()
        if request.user["role"] == "agency":
            cur.execute("""
                SELECT p.*, u.name AS client_name, u.email AS client_email
                FROM projects p JOIN users u ON u.id = p.client_id
                ORDER BY p.created_at DESC
            """)
        else:
            cur.execute("""
                SELECT p.*, u.name AS client_name, u.email AS client_email
                FROM projects p JOIN users u ON u.id = p.client_id
                WHERE p.client_id = %s
                ORDER BY p.created_at DESC
            """, (request.user["id"],))
        rows = cur.fetchall()
    return jsonify([dict(r) for r in rows])


# ── GET /api/projects/<id> ────────────────────────────────────
@project_bp.route("/api/projects/<int:project_id>", methods=["GET"])
@auth_required
def get_project(project_id):
    with db_conn() as conn:
        cur = conn.cursor()

        cur.execute("SELECT * FROM projects WHERE id = %s", (project_id,))
        project = cur.fetchone()

        if not project:
            return jsonify({"error": "Project not found"}), 404

        if request.user["role"] == "client" and project["client_id"] != request.user["id"]:
            return jsonify({"error": "Access denied"}), 403

        cur.execute(
            "SELECT * FROM milestones WHERE project_id = %s ORDER BY sort_order",
            (project_id,)
        )
        milestones = cur.fetchall()

        cur.execute(
            "SELECT * FROM timeline_events WHERE project_id = %s ORDER BY id",
            (project_id,)
        )
        timeline = cur.fetchall()

    result = dict(project)
    result["milestones"] = [dict(m) for m in milestones]
    result["timeline"]   = [dict(t) for t in timeline]

    # Serialise any datetime objects to ISO strings for JSON
    for key, val in result.items():
        if hasattr(val, "isoformat"):
            result[key] = val.isoformat()

    return jsonify(result)


# ── PATCH /api/projects/<id> ──────────────────────────────────
@project_bp.route("/api/projects/<int:project_id>", methods=["PATCH"])
@auth_required
@agency_only
def update_project(project_id):
    with db_conn() as conn:
        cur = conn.cursor()

        cur.execute("SELECT id FROM projects WHERE id = %s", (project_id,))
        if not cur.fetchone():
            return jsonify({"error": "Not found"}), 404

        data = request.get_json(silent=True) or {}

        # Build dynamic SET clause — only update fields that were sent
        fields, values = [], []
        for col in ("progress", "current_phase", "status"):
            if col in data:
                fields.append(f"{col} = %s")
                values.append(data[col])

        # alert_text may be explicitly null to clear it
        if "alert_text" in data:
            fields.append("alert_text = %s")
            values.append(data["alert_text"])  # None → NULL

        if fields:
            values.append(project_id)
            cur.execute(
                f"UPDATE projects SET {', '.join(fields)} WHERE id = %s",
                values,
            )
            conn.commit()

    return jsonify({"ok": True})


# ── POST /api/projects ────────────────────────────────────────
@project_bp.route("/api/projects", methods=["POST"])
@auth_required
@agency_only
def create_project():
    data      = request.get_json(silent=True) or {}
    client_id = data.get("client_id")
    title     = (data.get("title") or "").strip()

    if not client_id or not title:
        return jsonify({"error": "client_id and title required"}), 400

    with db_conn() as conn:
        cur = conn.cursor()

        cur.execute(
            "INSERT INTO projects (client_id, title) VALUES (%s, %s) RETURNING id",
            (client_id, title)
        )
        project_id = cur.fetchone()["id"]

        steps = data.get("milestones") or \
                ["Discovery", "Design", "Development", "Review", "Launch"]
        cur.executemany(
            "INSERT INTO milestones (project_id, name, status, sort_order) VALUES (%s,%s,%s,%s)",
            [
                (project_id, s if isinstance(s, str) else s["name"], "", i + 1)
                for i, s in enumerate(steps)
            ]
        )

        for name in ("General", "Design Feedback"):
            cur.execute(
                "INSERT INTO threads (project_id, name) VALUES (%s, %s)",
                (project_id, name)
            )

        conn.commit()

    return jsonify({"id": project_id, "ok": True}), 201


# ── PATCH /api/milestones/<id> ────────────────────────────────
@project_bp.route("/api/milestones/<int:milestone_id>", methods=["PATCH"])
@auth_required
@agency_only
def update_milestone(milestone_id):
    data   = request.get_json(silent=True) or {}
    status = data.get("status", "")

    if status not in ("", "active", "completed"):
        return jsonify({"error": "Invalid status"}), 400

    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "UPDATE milestones SET status = %s WHERE id = %s",
            (status, milestone_id)
        )
        conn.commit()

    return jsonify({"ok": True})


# ── POST /api/projects/<id>/timeline ─────────────────────────
@project_bp.route("/api/projects/<int:project_id>/timeline", methods=["POST"])
@auth_required
@agency_only
def add_timeline_event(project_id):
    data        = request.get_json(silent=True) or {}
    event_date  = (data.get("event_date")  or "").strip()
    description = (data.get("description") or "").strip()

    if not event_date or not description:
        return jsonify({"error": "event_date and description required"}), 400

    with db_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO timeline_events (project_id, event_date, description) VALUES (%s,%s,%s) RETURNING id",
            (project_id, event_date, description)
        )
        new_id = cur.fetchone()["id"]
        conn.commit()

    return jsonify({"id": new_id, "ok": True}), 201
