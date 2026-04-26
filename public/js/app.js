// ═══════════════════════════════════════════════════════
// app.js — Devign Portal Frontend
// Pure vanilla JS, talks to Node/SQLite REST API
// ═══════════════════════════════════════════════════════
"use strict";

// ── Config ───────────────────────────────────────────────
const API = ""; // same origin — empty string = relative paths

// ── State ────────────────────────────────────────────────
let session   = null;   // { token, user }
let project   = null;   // current project object
let threads   = [];
let activeThread = null;
let pollTimer = null;

// ── DOM refs ─────────────────────────────────────────────
const $ = id => document.getElementById(id);

// ═══════════════════════════════════════════════════════
// API HELPERS
// ═══════════════════════════════════════════════════════

async function api(method, path, body) {
  const opts = {
    method,
    headers: { "Content-Type": "application/json" }
  };
  if (session?.token) opts.headers["Authorization"] = "Bearer " + session.token;
  if (body !== undefined) opts.body = JSON.stringify(body);
  const res = await fetch(API + path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || "Request failed");
  return data;
}

const GET    = path        => api("GET",   path);
const POST   = (path, b)   => api("POST",  path, b);
const PATCH  = (path, b)   => api("PATCH", path, b);

// ═══════════════════════════════════════════════════════
// AUTH
// ═══════════════════════════════════════════════════════

function saveSession(data) {
  session = data;
  localStorage.setItem("devign_session", JSON.stringify(data));
}

function loadSession() {
  try {
    const raw = localStorage.getItem("devign_session");
    if (raw) session = JSON.parse(raw);
  } catch { session = null; }
}

function clearSession() {
  session = null;
  localStorage.removeItem("devign_session");
}

// ── Login ────────────────────────────────────────────────
$("loginBtn").addEventListener("click", async () => {
  const email    = $("loginEmail").value.trim();
  const password = $("loginPassword").value;
  const errEl    = $("loginError");

  errEl.classList.add("hidden");
  $("loginBtn").textContent = "Signing in…";
  $("loginBtn").disabled = true;

  try {
    const data = await POST("/api/login", { email, password });
    saveSession(data);
    bootApp();
  } catch (err) {
    errEl.textContent = err.message || "Login failed";
    errEl.classList.remove("hidden");
  } finally {
    $("loginBtn").textContent = "Sign In";
    $("loginBtn").disabled = false;
  }
});

// Enter key on password
$("loginPassword").addEventListener("keydown", e => {
  if (e.key === "Enter") $("loginBtn").click();
});

// Logout
$("logoutBtn").addEventListener("click", () => {
  clearSession();
  stopPolling();
  $("appShell").classList.add("hidden");
  $("loginScreen").classList.remove("hidden");
  project = null;
  threads = [];
  activeThread = null;
});

// ═══════════════════════════════════════════════════════
// BOOT
// ═══════════════════════════════════════════════════════

async function bootApp() {
  $("loginScreen").classList.add("hidden");
  $("appShell").classList.remove("hidden");

  // Show user info
  $("topbarUser").textContent = session.user.name;

  // Show agency-only elements
  if (session.user.role === "agency") {
    document.querySelectorAll(".agency-only").forEach(el => el.classList.remove("hidden"));
  }

  // Load first project
  try {
    const projects = await GET("/api/projects");
    if (projects.length === 0) {
      $("topbarProject").textContent = "No projects";
      return;
    }
    await loadProject(projects[0].id);
  } catch (err) {
    console.error("Boot error:", err);
  }

  // Agency: populate manage tab
  if (session.user.role === "agency") {
    loadManageTab();
  }

  // Poll for new messages every 8s
  startPolling();
}

// ── Load project ─────────────────────────────────────────
async function loadProject(projectId) {
  try {
    project = await GET(`/api/projects/${projectId}`);
    $("topbarProject").textContent = project.title;
    renderDashboard();
    renderTimeline();
    await loadThreads();
  } catch (err) {
    console.error("Project load error:", err);
  }
}

// ═══════════════════════════════════════════════════════
// DASHBOARD
// ═══════════════════════════════════════════════════════

function renderDashboard() {
  // Alert
  const alertEl = $("alertBanner");
  if (project.alert_text) {
    $("alertText").textContent = project.alert_text;
    alertEl.classList.remove("hidden");
  } else {
    alertEl.classList.add("hidden");
  }

  // Status pill
  $("statusPill").textContent = project.status;

  // Progress
  $("progressBar").style.width = project.progress + "%";
  $("progressPct").textContent  = project.progress + "% complete";
  $("currentPhase").textContent = project.current_phase;

  // Milestones
  const container = $("milestones");
  container.innerHTML = "";
  (project.milestones || []).forEach(m => {
    const el = document.createElement("span");
    el.className = "milestone " + m.status;
    el.textContent = m.name;
    container.appendChild(el);
  });

  // Agency edit fields
  if (session?.user.role === "agency") {
    $("editProgress").value = project.progress;
    $("editPhase").value    = project.current_phase;
    $("editAlert").value    = project.alert_text || "";
  }
}

// Agency: save project changes
$("saveProjectBtn")?.addEventListener("click", async () => {
  try {
    await PATCH(`/api/projects/${project.id}`, {
      progress:      parseInt($("editProgress").value, 10),
      current_phase: $("editPhase").value.trim(),
      alert_text:    $("editAlert").value.trim() || null
    });
    project = await GET(`/api/projects/${project.id}`);
    renderDashboard();
    flash($("saveProjectBtn"), "Saved ✓");
  } catch (err) {
    alert("Save failed: " + err.message);
  }
});

// ═══════════════════════════════════════════════════════
// TIMELINE
// ═══════════════════════════════════════════════════════

function renderTimeline() {
  const container = $("timelineList");
  container.innerHTML = "";
  (project.timeline || []).forEach(e => {
    const el = document.createElement("div");
    el.className = "timeline-event";
    el.innerHTML = `
      <div class="t-dot"></div>
      <div class="t-body">
        <div class="t-date">${escHtml(e.event_date)}</div>
        <div class="t-desc">${escHtml(e.description)}</div>
      </div>`;
    container.appendChild(el);
  });
}

// Agency: add timeline event
$("addEventBtn")?.addEventListener("click", async () => {
  const event_date   = $("newEventDate").value.trim();
  const description  = $("newEventDesc").value.trim();
  if (!event_date || !description) return alert("Fill in both fields.");
  try {
    await POST(`/api/projects/${project.id}/timeline`, { event_date, description });
    project = await GET(`/api/projects/${project.id}`);
    renderTimeline();
    $("newEventDate").value = "";
    $("newEventDesc").value = "";
    flash($("addEventBtn"), "Added ✓");
  } catch (err) {
    alert("Error: " + err.message);
  }
});

// ═══════════════════════════════════════════════════════
// MESSAGES
// ═══════════════════════════════════════════════════════

async function loadThreads() {
  threads = await GET(`/api/projects/${project.id}/threads`);
  renderThreadList();
  if (threads.length > 0) {
    await selectThread(threads[0]);
  }
}

function renderThreadList() {
  const container = $("threadList");
  container.innerHTML = "";
  threads.forEach(t => {
    const el = document.createElement("div");
    el.className = "thread-item" + (activeThread?.id === t.id ? " active" : "");
    el.textContent = t.name;
    el.onclick = () => selectThread(t);
    container.appendChild(el);
  });
}

async function selectThread(thread) {
  activeThread = thread;
  $("chatHeader").textContent = thread.name;
  renderThreadList();
  await loadMessages();
}

async function loadMessages() {
  if (!activeThread) return;
  try {
    const messages = await GET(`/api/threads/${activeThread.id}/messages`);
    renderMessages(messages);
  } catch (err) {
    console.error("Load messages:", err);
  }
}

function renderMessages(messages) {
  const container = $("chatMessages");
  // remember scroll position — only auto-scroll if near bottom
  const nearBottom = container.scrollHeight - container.scrollTop - container.clientHeight < 80;

  container.innerHTML = "";
  messages.forEach(msg => {
    const el = document.createElement("div");
    el.className = "msg " + msg.sender_role;
    const time = new Date(msg.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    el.innerHTML = `
      <div class="msg-meta">${escHtml(msg.sender_name)}</div>
      ${escHtml(msg.body)}
      <div class="msg-time">${time}</div>`;
    container.appendChild(el);
  });

  if (nearBottom || messages.length <= 2) {
    container.scrollTop = container.scrollHeight;
  }
}

// Send message
$("sendMsgBtn").addEventListener("click", sendMessage);
$("msgInput").addEventListener("keydown", e => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
});

async function sendMessage() {
  const body = $("msgInput").value.trim();
  if (!body || !activeThread) return;
  $("msgInput").value = "";
  try {
    await POST(`/api/threads/${activeThread.id}/messages`, { body });
    await loadMessages();
  } catch (err) {
    alert("Send failed: " + err.message);
    $("msgInput").value = body;
  }
}

// Agency: new thread
$("newThreadBtn")?.addEventListener("click", async () => {
  const name = prompt("Thread name:");
  if (!name?.trim()) return;
  try {
    await POST("/api/threads", { project_id: project.id, name: name.trim() });
    await loadThreads();
  } catch (err) {
    alert("Error: " + err.message);
  }
});

// ── Polling for new messages ──────────────────────────────
function startPolling() {
  stopPolling();
  pollTimer = setInterval(async () => {
    if (activeThread) await loadMessages();
  }, 8000);
}

function stopPolling() {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
}

// ═══════════════════════════════════════════════════════
// MANAGE TAB (agency only)
// ═══════════════════════════════════════════════════════

async function loadManageTab() {
  await refreshClientList();
  await populateClientSelect();
}

async function refreshClientList() {
  try {
    const clients = await GET("/api/clients");
    const container = $("clientList");
    container.innerHTML = "";
    if (clients.length === 0) {
      container.innerHTML = '<p style="color:var(--muted);font-size:13px;">No clients yet.</p>';
      return;
    }
    clients.forEach(c => {
      const el = document.createElement("div");
      el.className = "client-row";
      el.innerHTML = `
        <div>
          <div class="name">${escHtml(c.name)}</div>
          <div class="email">${escHtml(c.email)}</div>
        </div>
        <span style="font-size:11px;color:var(--muted);">#${c.id}</span>`;
      container.appendChild(el);
    });
  } catch (err) {
    console.error("Client list:", err);
  }
}

async function populateClientSelect() {
  try {
    const clients = await GET("/api/clients");
    const sel = $("projectClientSelect");
    sel.innerHTML = "";
    clients.forEach(c => {
      const opt = document.createElement("option");
      opt.value = c.id;
      opt.textContent = c.name + " (" + c.email + ")";
      sel.appendChild(opt);
    });
  } catch (err) {
    console.error("Client select:", err);
  }
}

$("createClientBtn")?.addEventListener("click", async () => {
  const name     = $("newClientName").value.trim();
  const email    = $("newClientEmail").value.trim();
  const password = $("newClientPass").value;
  const msg      = $("createClientMsg");

  if (!name || !email || !password) return showFormMsg(msg, "All fields required.", "err");
  try {
    await POST("/api/clients", { name, email, password });
    showFormMsg(msg, "Client created! They can log in with " + email, "ok");
    $("newClientName").value = "";
    $("newClientEmail").value = "";
    $("newClientPass").value = "";
    await refreshClientList();
    await populateClientSelect();
  } catch (err) {
    showFormMsg(msg, err.message, "err");
  }
});

$("createProjectBtn")?.addEventListener("click", async () => {
  const client_id = $("projectClientSelect").value;
  const title     = $("newProjectTitle").value.trim();
  const msg       = $("createProjectMsg");

  if (!client_id || !title) return showFormMsg(msg, "All fields required.", "err");
  try {
    const result = await POST("/api/projects", { client_id: parseInt(client_id), title });
    showFormMsg(msg, `Project "${title}" created (ID ${result.id})`, "ok");
    $("newProjectTitle").value = "";
    // Reload project list in sidebar
    await refreshSidebarProjects();
  } catch (err) {
    showFormMsg(msg, err.message, "err");
  }
});

async function refreshSidebarProjects() {
  try {
    const projects = await GET("/api/projects");
    const footer   = $("sidebarProjects");
    footer.innerHTML = "";
    if (projects.length <= 1) return;
    const label = document.createElement("p");
    label.style.cssText = "font-size:11px;text-transform:uppercase;letter-spacing:1px;color:var(--muted);padding:0 12px 6px;";
    label.textContent = "Projects";
    footer.appendChild(label);
    projects.forEach(p => {
      const btn = document.createElement("button");
      btn.style.cssText = "display:block;width:100%;text-align:left;padding:8px 12px;font-size:13px;color:var(--text-dim);border-radius:4px;transition:.15s;";
      btn.textContent = p.title;
      btn.onmouseenter = () => btn.style.background = "var(--ink-3)";
      btn.onmouseleave = () => btn.style.background = "";
      btn.onclick = () => loadProject(p.id);
      footer.appendChild(btn);
    });
  } catch {}
}

// ═══════════════════════════════════════════════════════
// TAB NAVIGATION
// ═══════════════════════════════════════════════════════

document.querySelectorAll(".nav-item").forEach(btn => {
  btn.addEventListener("click", () => {
    const tabId = btn.dataset.tab;

    document.querySelectorAll(".nav-item").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");

    document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
    $("tab-" + tabId)?.classList.add("active");

    // Close sidebar on mobile
    closeSidebar();

    // Load manage data on demand
    if (tabId === "manage" && session?.user.role === "agency") loadManageTab();
  });
});

// ── Mobile sidebar ────────────────────────────────────────
const sidebar  = document.querySelector(".sidebar");
const overlay  = document.createElement("div");
overlay.className = "sidebar-overlay";
document.body.appendChild(overlay);

$("hamburger").addEventListener("click", () => {
  sidebar.classList.toggle("open");
  overlay.classList.toggle("open");
});
overlay.addEventListener("click", closeSidebar);

function closeSidebar() {
  sidebar.classList.remove("open");
  overlay.classList.remove("open");
}

// ═══════════════════════════════════════════════════════
// UTILITIES
// ═══════════════════════════════════════════════════════

function escHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function flash(btn, text) {
  const orig = btn.textContent;
  btn.textContent = text;
  btn.style.background = "var(--success)";
  setTimeout(() => {
    btn.textContent = orig;
    btn.style.background = "";
  }, 2000);
}

function showFormMsg(el, text, type) {
  el.textContent = text;
  el.className = "form-msg " + type;
  el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 5000);
}

// ═══════════════════════════════════════════════════════
// INIT
// ═══════════════════════════════════════════════════════

loadSession();
if (session?.token) {
  bootApp();
} else {
  $("loginScreen").classList.remove("hidden");
}
