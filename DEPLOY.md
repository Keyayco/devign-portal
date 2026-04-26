# Devign Portal — Deployment Guide
## Supabase + Render | No Termux Required

---

## Architecture

```
Your Phone (browser)
       ↓  HTTPS
Render Web Service  (Flask + gunicorn)
       ↓  SSL/TLS
Supabase Postgres   (cloud database)
```

Everything runs in the cloud. You open a URL, that's it.

---

## Step 1 — Push code to GitHub

You need the project in a GitHub repo so Render can pull it.

**From your phone (GitHub mobile app or browser):**

1. Go to github.com → New repository → name it `devign-portal`
2. Make it **Private**
3. Don't initialise with README (you're pushing existing code)

**Upload files** — easiest from phone:
- In GitHub web, use "uploading an existing file"
- Upload the entire `devign-portal/` folder contents

Or if you have GitHub CLI on Termux (one-time):
```bash
pkg install git -y
cd ~/devign-portal
git init
git add .
git commit -m "initial commit"
git remote add origin https://github.com/YOUR_USERNAME/devign-portal.git
git push -u origin main
```

---

## Step 2 — Create Supabase project

1. Go to **supabase.com** → Sign up free
2. New project → give it a name (e.g. `devign`) → set a strong DB password → save it
3. Choose a region close to you
4. Wait ~2 minutes for it to provision

**Get your connection string:**
- Left sidebar → Settings → Database
- Scroll to **Connection string** → select **URI** tab
- Copy the string — looks like:
  ```
  postgresql://postgres:[YOUR-PASSWORD]@db.xxxxxxxxxxxx.supabase.co:5432/postgres
  ```
- Replace `[YOUR-PASSWORD]` with the password you set

> ⚠️ Keep this string private — it's full database access.

---

## Step 3 — Deploy on Render

1. Go to **render.com** → Sign up free (use GitHub login for easy access)
2. New → **Web Service**
3. Connect your GitHub repo (`devign-portal`)
4. Render detects `render.yaml` automatically — click **Apply**

If not using the blueprint, set manually:
| Field | Value |
|-------|-------|
| Runtime | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn server.app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 60` |
| Health Check Path | `/health` |

**Set environment variables** (Render → your service → Environment):

| Key | Value |
|-----|-------|
| `DATABASE_URL` | Your Supabase URI from Step 2 |
| `JWT_SECRET` | Click "Generate" — Render creates a secure random value |

5. Click **Deploy** — first build takes ~3 minutes

---

## Step 4 — Seed the database

Once deployed, open the **Render Shell** (your service → Shell tab):

```bash
python seed_db.py
```

Output:
```
✅ Database seeded.
   Agency  → agency@devign.co  / agency123
   Client  → client@acme.com   / client123
```

This only needs to run once. Re-running is safe — it checks first.

---

## Step 5 — Access your portal

Render gives you a URL like:
```
https://devign-portal.onrender.com
```

Open it on your phone. Done. No Termux. No local server.

**Share with clients:**
Just send them the URL + their login credentials.

---

## Step 6 — Change default passwords

In the Render Shell:

```bash
python -c "
import os, sys
sys.path.insert(0, 'server')
import bcrypt
from db import db_conn

with db_conn() as conn:
    cur = conn.cursor()
    h = bcrypt.hashpw(b'YOUR_NEW_AGENCY_PASSWORD', bcrypt.gensalt()).decode()
    cur.execute(\"UPDATE users SET password=%s WHERE email=%s\",
                (h, 'agency@devign.co'))
    conn.commit()
    print('Done')
"
```

---

## Free tier limits

| Service | Free limit | Impact |
|---------|-----------|--------|
| Render | 750 hrs/month, **spins down after 15 min idle** | First load after idle takes ~30s |
| Supabase | 500MB storage, 2 projects | More than enough |

**Fixing Render spin-down (optional):**
- Upgrade to Render Starter ($7/mo) — stays always on
- Or use a free uptime monitor (UptimeRobot) to ping `/health` every 10 min

---

## Updating the portal

Make changes to your code → push to GitHub:
```bash
git add .
git commit -m "update"
git push
```
Render auto-deploys on every push to `main`. No action needed.

---

## Environment variables reference

| Variable | Where | Purpose |
|----------|-------|---------|
| `DATABASE_URL` | Render | Supabase Postgres URI |
| `JWT_SECRET` | Render | Signs auth tokens — never share |
| `PORT` | Auto-set by Render | Don't set manually |

---

## Project structure (final)

```
devign-portal/
├── public/                    ← Frontend (served by Flask)
│   ├── index.html
│   ├── css/styles.css
│   └── js/app.js
├── server/
│   ├── app.py                 ← Flask entry point + gunicorn target
│   ├── auth.py                ← JWT create/decode + decorators
│   ├── db.py                  ← Postgres pool + schema + seed
│   └── routes/
│       ├── auth_routes.py
│       ├── project_routes.py
│       ├── message_routes.py
│       └── client_routes.py
├── render.yaml                ← Render deployment blueprint
├── requirements.txt           ← flask, psycopg2-binary, gunicorn, bcrypt, pyjwt
├── seed_db.py                 ← One-time DB initialisation script
└── DEPLOY.md                  ← This file
```

---

## Troubleshooting

**Render build fails:**
Check build logs — usually a missing package. Confirm `requirements.txt` has all 6 packages.

**`DATABASE_URL` connection refused:**
- Check the URI is complete (password replaced, not `[YOUR-PASSWORD]`)
- Supabase → Settings → Database → confirm "SSL mode: require" is on

**`500 Internal Server Error` on first load:**
DB probably not seeded. Open Render Shell → `python seed_db.py`

**Login says "Invalid credentials" after seeding:**
Use exact emails: `agency@devign.co` and `client@acme.com`

**Render free tier cold start (30s delay):**
Normal behaviour. First request after 15min idle wakes the service.
Sign up for UptimeRobot (free) → monitor `https://your-app.onrender.com/health` every 10 min to prevent spin-down.
