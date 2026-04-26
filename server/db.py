# ============================================================
# db.py — Postgres connection pool + schema + seed
# Driver: psycopg2  |  Host: Supabase
# ============================================================
import os
import bcrypt
import psycopg2
import psycopg2.extras          # RealDictCursor — rows as plain dicts
from psycopg2 import pool as pg_pool

# ── Connection pool ──────────────────────────────────────────
# Render free tier is single-threaded enough that 1-5 conns is fine.
# DATABASE_URL is set automatically by Render when you link Supabase,
# or paste it manually from Supabase → Settings → Database → URI.
_pool: pg_pool.ThreadedConnectionPool | None = None


def _get_pool() -> pg_pool.ThreadedConnectionPool:
    global _pool
    if _pool is None or _pool.closed:
        url = os.environ["DATABASE_URL"]
        # Supabase URIs use postgres:// — psycopg2 needs postgresql://
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        _pool = pg_pool.ThreadedConnectionPool(
            minconn=1,
            maxconn=5,
            dsn=url,
            sslmode="require",      # Supabase always requires TLS
        )
    return _pool


def get_connection():
    """
    Borrow a connection from the pool.
    Always return it with release_connection() when done,
    or use the context manager pattern in routes.
    Cursor factory: RealDictCursor so rows behave like plain dicts.
    """
    conn = _get_pool().getconn()
    conn.autocommit = False
    return conn


def release_connection(conn):
    """Return a connection to the pool (even after errors)."""
    try:
        _get_pool().putconn(conn)
    except Exception:
        pass


# ── Context manager helper ───────────────────────────────────
from contextlib import contextmanager

@contextmanager
def db_conn():
    """
    Usage:
        with db_conn() as conn:
            cur = conn.cursor()
            ...
            conn.commit()
    Connection is always returned to pool on exit.
    """
    conn = get_connection()
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    finally:
        release_connection(conn)


# ── Schema ───────────────────────────────────────────────────
# Uses standard SQL — compatible with Supabase (Postgres 15+).
# SERIAL = auto-increment integer primary key.
# Constraints mirror the SQLite version exactly.

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id         SERIAL PRIMARY KEY,
    name       TEXT        NOT NULL,
    email      TEXT        NOT NULL UNIQUE,
    password   TEXT        NOT NULL,
    role       TEXT        NOT NULL CHECK (role IN ('agency','client')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS projects (
    id            SERIAL PRIMARY KEY,
    client_id     INT         NOT NULL REFERENCES users(id),
    title         TEXT        NOT NULL,
    status        TEXT        NOT NULL DEFAULT 'In Progress',
    progress      INT         NOT NULL DEFAULT 0
                                  CHECK (progress BETWEEN 0 AND 100),
    current_phase TEXT        NOT NULL DEFAULT 'Discovery',
    alert_text    TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS milestones (
    id         SERIAL PRIMARY KEY,
    project_id INT  NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name       TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT ''
                        CHECK (status IN ('','active','completed')),
    sort_order INT  NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS timeline_events (
    id          SERIAL PRIMARY KEY,
    project_id  INT         NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    event_date  TEXT        NOT NULL,
    description TEXT        NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS threads (
    id         SERIAL PRIMARY KEY,
    project_id INT         NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name       TEXT        NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS messages (
    id          SERIAL PRIMARY KEY,
    thread_id   INT         NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
    sender_id   INT         NOT NULL REFERENCES users(id),
    sender_role TEXT        NOT NULL,
    sender_name TEXT        NOT NULL,
    body        TEXT        NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


def init_db():
    """Create tables and seed demo data if users table is empty."""
    with db_conn() as conn:
        cur = conn.cursor()

        # Create all tables
        cur.execute(SCHEMA)
        conn.commit()

        # Check if already seeded
        cur.execute("SELECT COUNT(*) AS c FROM users")
        count = cur.fetchone()["c"]
        if count > 0:
            print("✅ Database already initialised.")
            return

        # ── Seed ────────────────────────────────────────────
        agency_hash = bcrypt.hashpw(b"agency123", bcrypt.gensalt()).decode()
        client_hash = bcrypt.hashpw(b"client123", bcrypt.gensalt()).decode()

        # Agency user
        cur.execute(
            "INSERT INTO users (name,email,password,role) VALUES (%s,%s,%s,%s) RETURNING id",
            ("Devign Agency", "agency@devign.co", agency_hash, "agency"),
        )
        agency_id = cur.fetchone()["id"]

        # Demo client
        cur.execute(
            "INSERT INTO users (name,email,password,role) VALUES (%s,%s,%s,%s) RETURNING id",
            ("Acme Corp", "client@acme.com", client_hash, "client"),
        )
        client_id = cur.fetchone()["id"]

        # Project
        cur.execute(
            """INSERT INTO projects
                   (client_id,title,status,progress,current_phase,alert_text)
               VALUES (%s,%s,%s,%s,%s,%s) RETURNING id""",
            (
                client_id,
                "Website Redesign",
                "In Progress",
                65,
                "Development",
                "Waiting for your feedback on Homepage Design",
            ),
        )
        project_id = cur.fetchone()["id"]

        # Milestones
        milestones = [
            ("Discovery",   "completed", 1),
            ("Design",      "completed", 2),
            ("Development", "active",    3),
            ("Review",      "",          4),
            ("Launch",      "",          5),
        ]
        cur.executemany(
            "INSERT INTO milestones (project_id,name,status,sort_order) VALUES (%s,%s,%s,%s)",
            [(project_id, *m) for m in milestones],
        )

        # Timeline
        events = [
            ("Apr 10", "Project kicked off"),
            ("Apr 15", "Wireframes approved"),
            ("Apr 20", "Design phase completed"),
        ]
        cur.executemany(
            "INSERT INTO timeline_events (project_id,event_date,description) VALUES (%s,%s,%s)",
            [(project_id, *e) for e in events],
        )

        # Threads
        cur.execute(
            "INSERT INTO threads (project_id,name) VALUES (%s,%s) RETURNING id",
            (project_id, "General"),
        )
        t1_id = cur.fetchone()["id"]
        cur.execute(
            "INSERT INTO threads (project_id,name) VALUES (%s,%s)",
            (project_id, "Design Feedback"),
        )

        # Welcome message
        cur.execute(
            """INSERT INTO messages
                   (thread_id,sender_id,sender_role,sender_name,body)
               VALUES (%s,%s,%s,%s,%s)""",
            (
                t1_id,
                agency_id,
                "agency",
                "Devign Agency",
                "Welcome to your project portal! Use this space to ask questions and share feedback.",
            ),
        )

        conn.commit()

    print("✅ Database seeded.")
    print("   Agency  → agency@devign.co  / agency123")
    print("   Client  → client@acme.com   / client123")
