#!/usr/bin/env python3
# ============================================================
# app.py — Devign Portal | Flask entry point
# Runs on Render — database on Supabase Postgres
#
# Start command (Render): gunicorn server.app:app
# ============================================================
import os
import sys

# Allow imports from this directory when running directly
sys.path.insert(0, os.path.dirname(__file__))

import psycopg2.extras
from flask      import Flask, send_from_directory, jsonify
from flask_cors import CORS

from db                       import init_db
from routes.auth_routes       import auth_bp
from routes.project_routes    import project_bp
from routes.message_routes    import message_bp
from routes.client_routes     import client_bp

# ── psycopg2 cursor factory ───────────────────────────────────
# Register globally so every cursor returns RealDictRow (dict-like).
psycopg2.extras.register_default_jsonb(globally=True)

# Monkey-patch pool connections to always use RealDictCursor
import psycopg2
_orig_connect = psycopg2.connect

def _patched_connect(*args, **kwargs):
    kwargs.setdefault("cursor_factory", psycopg2.extras.RealDictCursor)
    return _orig_connect(*args, **kwargs)

psycopg2.connect = _patched_connect

# ── Flask app ─────────────────────────────────────────────────
PUBLIC_DIR = os.path.join(os.path.dirname(__file__), "../public")

app = Flask(__name__, static_folder=None)
CORS(app, resources={r"/api/*": {"origins": "*"}})  # API open to browser


# ── Blueprints ────────────────────────────────────────────────
app.register_blueprint(auth_bp)
app.register_blueprint(project_bp)
app.register_blueprint(message_bp)
app.register_blueprint(client_bp)


# ── Health check (Render pings this to confirm service is up) ─
@app.route("/health")
def health():
    return jsonify({"status": "ok"}), 200


# ── Serve frontend ────────────────────────────────────────────
@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_spa(path):
    target = os.path.join(PUBLIC_DIR, path)
    if path and os.path.isfile(target):
        directory, filename = os.path.split(target)
        return send_from_directory(directory, filename)
    return send_from_directory(PUBLIC_DIR, "index.html")


# ── Error handlers ────────────────────────────────────────────
@app.errorhandler(404)
def not_found(_):
    return send_from_directory(PUBLIC_DIR, "index.html")

@app.errorhandler(500)
def server_error(e):
    app.logger.error("500 error: %s", e)
    return jsonify({"error": "Internal server error"}), 500


# ── Local dev entry point ─────────────────────────────────────
# On Render, gunicorn imports `app` directly — this block is skipped.
if __name__ == "__main__":
    PORT = int(os.environ.get("PORT", 3000))
    print("\n🐍 Devign Portal — Flask + Supabase Postgres")
    init_db()
    print(f"\n🚀 Running on http://0.0.0.0:{PORT}\n")
    app.run(host="0.0.0.0", port=PORT, debug=False, use_reloader=False)
