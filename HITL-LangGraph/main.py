"""
EIDIKO AI Agent — FastAPI Application (port 8014)
=================================================
Auth endpoints:
  POST /api/auth/register   → create account
  POST /api/auth/login      → get session token
  POST /api/auth/logout     → invalidate token
  GET  /api/auth/me         → current user info

All /api/chat and /api/admin/* routes require a valid session token
passed as:  Authorization: Bearer <token>
"""

import os
import uuid
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
import uvicorn

import config
from graph import agent_graph, load_snapshot, list_snapshots
from auth import register_user, login_user, verify_session, logout_user, list_users

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

BASE_DIR   = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"

# ── Pydantic models ───────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    username:  str
    email:     str
    password:  str
    full_name: Optional[str] = ""

class LoginRequest(BaseModel):
    username: str   # username or email
    password: str

class ChatRequest(BaseModel):
    message:   str
    thread_id: Optional[str] = None

class AdminAction(BaseModel):
    note: Optional[str] = None

class ChatResponse(BaseModel):
    thread_id:  str
    status:     str
    messages:   list[str]
    result:     Optional[str] = None
    next_action: Optional[str] = None

# ── FastAPI app ───────────────────────────────────────────────────────────────

app = FastAPI(title=config.APP_NAME, version=config.APP_VERSION, docs_url="/docs")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

STATIC_DIR.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# ── Auth dependency ───────────────────────────────────────────────────────────

bearer = HTTPBearer(auto_error=False)

def get_current_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
) -> dict:
    token   = creds.credentials if creds else None
    session = verify_session(token)
    if not session:
        raise HTTPException(401, "Not authenticated. Please log in.")
    return session

def optional_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer),
) -> Optional[dict]:
    token = creds.credentials if creds else None
    return verify_session(token)

# ── UI (public) ───────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
@app.get("/admin", response_class=HTMLResponse)
async def spa():
    with open(str(STATIC_DIR / "index.html"), encoding="utf-8") as f:
        return HTMLResponse(f.read())

# ── Auth endpoints (public) ───────────────────────────────────────────────────

@app.post("/api/auth/register")
async def register(req: RegisterRequest):
    result = register_user(
        username  = req.username,
        email     = req.email,
        password  = req.password,
        full_name = req.full_name or "",
    )
    if not result["success"]:
        raise HTTPException(400, result["error"])
    return {"message": f"Account created for {result['username']}. Please log in."}


@app.post("/api/auth/login")
async def login(req: LoginRequest):
    result = login_user(req.username, req.password)
    if not result["success"]:
        raise HTTPException(401, result["error"])
    return result


@app.post("/api/auth/logout")
async def logout(creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer)):
    token = creds.credentials if creds else None
    logout_user(token)
    return {"message": "Logged out successfully."}


@app.get("/api/auth/me")
async def me(user: dict = Depends(get_current_user)):
    return user

# ── Health (public) ───────────────────────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {
        "status": "ok", "app": config.APP_NAME,
        "version": config.APP_VERSION, "port": config.APP_PORT,
    }

# ── Test email (protected) ────────────────────────────────────────────────────

@app.get("/api/admin/test-email")
async def test_email(to: str = None, user: dict = Depends(get_current_user)):
    """Send a test email to verify SMTP is working."""
    from email_service import send_admin_email
    ok = send_admin_email(
        thread_id    = "TEST-0000",
        user_request = "This is a SMTP test from EIDIKO AI Agent.",
        approve_url  = config.BASE_URL + "/api/admin/approve/TEST-0000",
        reject_url   = config.BASE_URL + "/api/admin/reject/TEST-0000",
    )
    recipient = to or config.ADMIN_EMAIL
    return {"success": ok, "message": f"Test email {'sent' if ok else 'failed (check console/logs)'} to {recipient}"}

# ── Chat API (protected) ──────────────────────────────────────────────────────

@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, user: dict = Depends(get_current_user)):
    if not req.message.strip():
        raise HTTPException(400, "Message cannot be empty.")

    thread_id = req.thread_id or str(uuid.uuid4())
    g_config  = {"configurable": {"thread_id": thread_id}}

    existing = agent_graph.get_state(g_config)
    if existing and existing.values:
        ev = existing.values
        return ChatResponse(
            thread_id    = thread_id,
            status       = ev.get("status", "unknown"),
            messages     = [f"Thread #{thread_id[:8]} exists. Status: {ev.get('status')}."],
            result       = ev.get("execution_result"),
            next_action  = "poll_status",
        )

    now = datetime.now().isoformat()
    initial_state = {
        "thread_id":        thread_id,
        "user_request":     req.message.strip(),
        "email_sent":       False,
        "admin_approved":   None,
        "admin_note":       None,
        "execution_result": None,
        "messages":         [],
        "status":           "initiated",
        "created_at":       now,
        "updated_at":       now,
    }

    try:
        result = agent_graph.invoke(initial_state, g_config)
    except Exception as exc:
        logger.exception(f"Graph error for thread {thread_id}")
        raise HTTPException(500, str(exc))

    return ChatResponse(
        thread_id    = thread_id,
        status       = result.get("status", "awaiting_approval"),
        messages     = result.get("messages", []),
        result       = result.get("execution_result"),
        next_action  = "await_admin_approval",
    )

# ── Status (protected) ────────────────────────────────────────────────────────

@app.get("/api/status/{thread_id}")
async def get_status(thread_id: str, user: dict = Depends(get_current_user)):
    g_config = {"configurable": {"thread_id": thread_id}}
    snapshot = agent_graph.get_state(g_config)
    if not snapshot or not snapshot.values:
        file_snap = load_snapshot(thread_id)
        if file_snap:
            return file_snap
        raise HTTPException(404, f"Thread '{thread_id}' not found.")
    sv = snapshot.values
    return {
        "thread_id":        thread_id,
        "status":           sv.get("status"),
        "user_request":     sv.get("user_request"),
        "email_sent":       sv.get("email_sent"),
        "admin_approved":   sv.get("admin_approved"),
        "admin_note":       sv.get("admin_note"),
        "execution_result": sv.get("execution_result"),
        "messages":         sv.get("messages", []),
        "created_at":       sv.get("created_at"),
        "updated_at":       sv.get("updated_at"),
        "next_nodes":       list(snapshot.next) if snapshot.next else [],
    }

# ── Admin actions (protected) ─────────────────────────────────────────────────

def _resume(thread_id: str, patch: dict) -> dict:
    g_config = {"configurable": {"thread_id": thread_id}}
    snapshot = agent_graph.get_state(g_config)
    if not snapshot or not snapshot.values:
        raise HTTPException(404, f"Thread '{thread_id}' not found.")
    if snapshot.values.get("status") != "awaiting_approval":
        raise HTTPException(400, f"Not awaiting approval. Status: {snapshot.values.get('status')}")
    agent_graph.update_state(g_config, patch)
    try:
        return agent_graph.invoke(None, g_config)
    except Exception as exc:
        raise HTTPException(500, f"Resume error: {exc}")


@app.post("/api/admin/approve/{thread_id}")
async def approve(thread_id: str, action: AdminAction = None, user: dict = Depends(get_current_user)):
    note   = (action.note if action else None) or f"Approved by {user['username']} ✅"
    result = _resume(thread_id, {
        "admin_approved": True, "admin_note": note,
        "status": "approved", "updated_at": datetime.now().isoformat(),
    })
    return {"thread_id": thread_id, "action": "approved",
            "status": result.get("status"), "messages": result.get("messages", []),
            "execution_result": result.get("execution_result")}


@app.post("/api/admin/reject/{thread_id}")
async def reject(thread_id: str, action: AdminAction = None, user: dict = Depends(get_current_user)):
    note   = (action.note if action else None) or f"Rejected by {user['username']} ❌"
    result = _resume(thread_id, {
        "admin_approved": False, "admin_note": note,
        "status": "rejected", "updated_at": datetime.now().isoformat(),
    })
    return {"thread_id": thread_id, "action": "rejected",
            "status": result.get("status"), "messages": result.get("messages", [])}


@app.get("/api/admin/pending")
async def pending(user: dict = Depends(get_current_user)):
    items = list_snapshots("awaiting_approval")
    return {"pending": items, "count": len(items)}


@app.get("/api/admin/all")
async def all_threads(user: dict = Depends(get_current_user)):
    items = list_snapshots()
    return {"threads": items, "count": len(items)}


@app.get("/api/admin/users")
async def admin_users(user: dict = Depends(get_current_user)):
    return {"users": list_users()}


# Email link approve/reject (GET, for email click-through)
@app.get("/api/admin/approve/{thread_id}", response_class=HTMLResponse)
async def approve_link(thread_id: str):
    try:
        _resume(thread_id, {
            "admin_approved": True, "admin_note": "Approved via email link ✅",
            "status": "approved", "updated_at": datetime.now().isoformat(),
        })
        msg, color = "✅ Request APPROVED and executed!", "#22c55e"
    except HTTPException as e:
        msg, color = f"❌ {e.detail}", "#ef4444"
    return HTMLResponse(_simple_page(thread_id, msg, color))


@app.get("/api/admin/reject/{thread_id}", response_class=HTMLResponse)
async def reject_link(thread_id: str):
    try:
        _resume(thread_id, {
            "admin_approved": False, "admin_note": "Rejected via email link ❌",
            "status": "rejected", "updated_at": datetime.now().isoformat(),
        })
        msg, color = "❌ Request REJECTED.", "#ef4444"
    except HTTPException as e:
        msg, color = f"⚠️ {e.detail}", "#f59e0b"
    return HTMLResponse(_simple_page(thread_id, msg, color))


def _simple_page(tid, msg, color):
    return f"""<!DOCTYPE html><html><head><meta charset="UTF-8"><title>EIDIKO</title>
<style>body{{font-family:Arial;background:#060c18;color:#dce8ff;display:flex;
align-items:center;justify-content:center;height:100vh;margin:0}}
.c{{background:#0d1826;border:1px solid #1e3050;border-radius:16px;padding:40px 48px;text-align:center;max-width:440px}}
h2{{color:{color}}}a{{color:#00c8ff}}</style></head>
<body><div class="c"><div style="font-size:48px">🤖</div><h2>{msg}</h2>
<p>Thread: <code>#{tid[:8].upper()}</code></p><br>
<a href="/">← Return to EIDIKO</a></div></body></html>"""


if __name__ == "__main__":
    logger.info(f"🚀 Starting {config.APP_NAME} on http://0.0.0.0:{config.APP_PORT}")
    uvicorn.run("main:app", host="0.0.0.0", port=config.APP_PORT, reload=True, log_level="info")