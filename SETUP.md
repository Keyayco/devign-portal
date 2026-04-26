# Devign Portal — Setup Guide
## Galaxy A56 + Termux | Node.js or Python Flask

---

## Which backend should I use?

| | Node.js | Flask (Python) |
|---|---|---|
| Install time | Slower (compiles native code) | Faster (pure Python) |
| Termux issues | `better-sqlite3` may need build tools | Almost none |
| SQLite | `better-sqlite3` | Built into Python |
| Start command | `npm start` | `python server/app.py` |
| **Recommendation** | Fine if Node already works | **Easier on Termux** |

Both backends are 100% compatible with the same frontend and the same `db/devign.db` file. You can switch between them freely — they share the database.

---

## 1. Install Termux

Download from F-Droid (recommended):
- https://f-droid.org/packages/com.termux/

---

## 2. First-time Termux setup

```bash
pkg update && pkg upgrade -y
```

---

## 3. Transfer the project

**USB:**
```bash
cp -r /sdcard/devign-portal ~/devign-portal
```

**Git:**
```bash
pkg install git -y
git clone https://github.com/YOUR_USERNAME/devign-portal.git ~/devign-portal
```

**Zip:**
```bash
pkg install unzip -y
cp /sdcard/Download/devign-portal.zip ~/
cd ~ && unzip devign-portal.zip
```

---

## FLASK BACKEND (recommended for Termux)

### Install

```bash
pkg install python -y
cd ~/devign-portal
pip install flask flask-cors bcrypt pyjwt
```

No native compilation. Completes in under 60 seconds.

### Start

```bash
python server/app.py
```

Expected output:
```
🐍 Devign Portal — Flask backend
   Initialising database…
✅ Database seeded.
   Agency  → agency@devign.co  / agency123
   Client  → client@acme.com   / client123

🚀 Running on http://0.0.0.0:3000
```

---

## NODE.JS BACKEND (alternative)

### Install

```bash
pkg install nodejs python make clang -y
cd ~/devign-portal
npm install
```

> ⚠ better-sqlite3 compiles native C++. Takes 3-6 min on A56.
> If it fails: `pkg install binutils -y` then retry `npm install`.

### Start

```bash
npm start
```

---

## 4. Access the portal

**On your phone:**
Open Chrome → `http://localhost:3000`

**Client on same WiFi:**
```bash
ip addr show wlan0 | grep 'inet '
# e.g. 192.168.1.42
```
Client opens: `http://192.168.1.42:3000`

**Client on different network (ngrok tunnel):**
```bash
pkg install wget -y
wget https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-linux-arm64.tgz
tar -xzf ngrok-v3-stable-linux-arm64.tgz
./ngrok config add-authtoken YOUR_TOKEN_FROM_NGROK_COM
./ngrok http 3000
```
Share the `https://xxx.ngrok.io` URL with your client.

---

## 5. Login credentials (demo)

| Role | Email | Password |
|------|-------|----------|
| Agency | agency@devign.co | agency123 |
| Client | client@acme.com | client123 |

Change agency password:
```bash
cd ~/devign-portal
python -c "
import bcrypt, sqlite3
conn = sqlite3.connect('db/devign.db')
h = bcrypt.hashpw(b'YOURNEWPASSWORD', bcrypt.gensalt()).decode()
conn.execute(\"UPDATE users SET password=? WHERE email=?\", (h, 'agency@devign.co'))
conn.commit()
print('Password updated.')
"
```

---

## 6. Daily workflow

```bash
# Open Termux
cd ~/devign-portal
python server/app.py

# Open Chrome → localhost:3000
# Leave Termux running in background
```

Keep server alive when switching apps:
- Pin the Termux notification
- Or: install Termux:API app → run `termux-wake-lock`

---

## 7. Project structure

```
devign-portal/
├── public/                    ← Frontend (HTML/CSS/JS)
│   ├── index.html
│   ├── css/styles.css
│   └── js/app.js
├── server/                    ← Flask backend
│   ├── app.py                 ← Entry point
│   ├── auth.py                ← JWT + decorators
│   ├── db.py                  ← Schema + seed
│   └── routes/
│       ├── auth_routes.py
│       ├── project_routes.py
│       ├── message_routes.py
│       └── client_routes.py
├── db/
│   └── devign.db              ← SQLite (auto-created)
├── requirements.txt
├── package.json
└── SETUP.md
```

---

## 8. API reference

| Method | Path | Auth | Notes |
|--------|------|------|-------|
| POST | /api/login | — | Returns JWT |
| GET | /api/projects | Both | Clients see own only |
| GET | /api/projects/:id | Both | Includes milestones + timeline |
| PATCH | /api/projects/:id | Agency | Update progress/phase/alert |
| POST | /api/projects | Agency | Create project |
| PATCH | /api/milestones/:id | Agency | Update milestone status |
| POST | /api/projects/:id/timeline | Agency | Add event |
| GET | /api/projects/:id/threads | Both | |
| POST | /api/threads | Agency | Create thread |
| GET | /api/threads/:id/messages | Both | |
| POST | /api/threads/:id/messages | Both | Send message |
| GET | /api/clients | Agency | |
| POST | /api/clients | Agency | Create client account |

---

## Troubleshooting

**ModuleNotFoundError:**
```bash
pip install flask flask-cors bcrypt pyjwt
```

**Port in use:**
```bash
PORT=3001 python server/app.py
```

**Reset database:**
```bash
rm db/devign.db
python server/app.py
```

**Client can't connect:**
- Same WiFi required (unless using ngrok)
- Check IP: `ip addr show wlan0`
