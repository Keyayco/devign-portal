#!/usr/bin/env python3
"""
seed_db.py — Run once to create tables and insert demo data.

Usage (local or from Render shell):
    DATABASE_URL="postgresql://..." python seed_db.py

Render Shell:
    Go to your service → Shell tab → paste the above with your URL.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "server"))

if not os.environ.get("DATABASE_URL"):
    print("❌  Set DATABASE_URL before running.")
    print('   export DATABASE_URL="postgresql://user:pass@host:5432/db?sslmode=require"')
    sys.exit(1)

from db import init_db
init_db()
