# 🤖 EIDIKO AI Agent — LangGraph HITL Platform

**Human-in-the-Loop LangGraph agent** with file-based state persistence, email notifications, and a polished chat UI.  
Runs on **port 8014**.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     EIDIKO AI Agent (port 8014)                 │
│                                                                 │
│  Browser (Chat UI)                                              │
│       │                                                         │
│       ▼                                                         │
│  FastAPI (main.py)                                              │
│       │                                                         │
│       ▼                                                         │
│  LangGraph Agent (graph.py)                                     │
│  ┌────────────────────────────────────────────────────────┐    │
│  │                                                        │    │
│  │  [START]                                               │    │
│  │     │                                                  │    │
│  │     ▼                                                  │    │
│  │  ┌──────────────┐                                      │    │
│  │  │ request_node │  ← NODE 1                            │    │
│  │  │              │    • Validates user request           │    │
│  │  │              │    • Sends admin email notification   │    │
│  │  │              │    • Saves JSON snapshot to disk ✅   │    │
│  │  └──────┬───────┘                                      │    │
│  │         │                                              │    │
│  │    ⏸  INTERRUPT (HITL gate)                           │    │
│  │         │  ← graph pauses here, state saved to SQLite  │    │
│  │         │  ← admin must approve/reject via API/UI      │    │
│  │         │                                              │    │
│  │         ▼                                              │    │
│  │  ┌──────────────┐                                      │    │
│  │  │ execute_node │  ← NODE 2                            │    │
│  │  │              │    • Runs after admin approval       │    │
│  │  │              │    • Handles approve / reject paths  │    │
│  │  │              │    • Saves final JSON snapshot ✅    │    │
│  │  └──────┬───────┘                                      │    │
│  │         │                                              │    │
│  │       [END]                                            │    │
│  └────────────────────────────────────────────────────────┘    │
│                                                                 │
│  State Persistence                                              │
│  ├── SQLite DB  : ./data/eidiko_checkpoint.db  (LangGraph)     │
│  └── JSON files : ./data/state_snapshots/<thread_id>.json      │
└─────────────────────────────────────────────────────────────────┘
```

## File Structure

```
eidiko-hitl-agent/
├── main.py              ← FastAPI app, all API endpoints
├── graph.py             ← LangGraph nodes, state schema, graph builder
├── email_service.py     ← Admin email notifications (dry-run or real SMTP)
├── config.py            ← All settings (env-driven)
├── requirements.txt
├── .env.example         ← Copy to .env
├── static/
│   └── index.html       ← Chat + Admin UI (single-page app)
└── data/                ← Created automatically at runtime
    ├── eidiko_checkpoint.db        ← SQLite (LangGraph state machine)
    └── state_snapshots/
        └── <thread-id>.json        ← Human-readable per-thread snapshots
```

---

## Quickstart

### 1. Prerequisites
```bash
python3 --version   # 3.11+ recommended
```

### 2. Clone / enter project directory
```bash
cd eidiko-hitl-agent
```

### 3. Create virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
```

### 4. Install dependencies
```bash
pip install -r requirements.txt
```

### 5. Configure environment
```bash
cp .env.example .env
# Edit .env — minimum required: keep EMAIL_DRY_RUN=true for local testing
```

### 6. Run the server
```bash
python main.py
```

The console will show:
```
🚀 Starting EIDIKO AI Agent on http://0.0.0.0:8014
   Email dry-run : True
   Checkpoint DB : ./data/eidiko_checkpoint.db
   State snapshots: ./data/state_snapshots/
```

### 7. Open the UI
```
http://localhost:8014
```

---

## Testing the HITL Flow (step by step)

### Step 1 — Submit a request (via UI or curl)

**Via UI:** Open http://localhost:8014 → type a request → Send

**Via curl:**
```bash
curl -s -X POST http://localhost:8014/api/chat \
     -H "Content-Type: application/json" \
     -d '{"message": "Deploy the latest build to production"}' | python3 -m json.tool
```

Response:
```json
{
  "thread_id": "abc12345-...",
  "status": "awaiting_approval",
  "messages": ["📥 Request received: ...", "📧 Admin notification sent...", "⏳ Waiting for admin approval..."]
}
```

The server console prints (in dry-run mode):
```
=================================================================
  📧  EMAIL NOTIFICATION  [DRY RUN — set EMAIL_DRY_RUN=false]
=================================================================
  To      : admin@eidiko.com
  Subject : [EIDIKO AI] Approval Required — #ABC12345

  ✅ APPROVE → POST  http://localhost:8014/api/admin/approve/<thread_id>
     curl -X POST 'http://localhost:8014/api/admin/approve/<thread_id>' \
          -H 'Content-Type: application/json' \
          -d '{"note": "Looks good, approved!"}'

  ❌ REJECT  → POST  http://localhost:8014/api/admin/reject/<thread_id>
=================================================================
```

### Step 2 — State is saved to disk (check immediately)
```bash
# SQLite checkpoint (LangGraph internal)
ls -la data/eidiko_checkpoint.db

# Human-readable JSON snapshot (written by request_node)
cat data/state_snapshots/<first-8-chars-of-thread-id>.json
```

### Step 3 — Admin approves (resume graph)
```bash
curl -s -X POST "http://localhost:8014/api/admin/approve/<THREAD_ID>" \
     -H "Content-Type: application/json" \
     -d '{"note": "Reviewed and approved!"}' | python3 -m json.tool
```

Or via Admin UI tab → Approve button.

### Step 4 — Check final state
```bash
curl -s http://localhost:8014/api/status/<THREAD_ID> | python3 -m json.tool
cat data/state_snapshots/<thread-id>.json
```

### Reject example
```bash
curl -s -X POST "http://localhost:8014/api/admin/reject/<THREAD_ID>" \
     -H "Content-Type: application/json" \
     -d '{"note": "Security policy violation — not authorized"}' | python3 -m json.tool
```

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET`  | `/` | Chat UI |
| `GET`  | `/admin` | Admin dashboard |
| `POST` | `/api/chat` | Submit request (starts graph) |
| `GET`  | `/api/status/{thread_id}` | Poll thread status |
| `GET`  | `/api/history/{thread_id}` | Full LangGraph state history |
| `POST` | `/api/admin/approve/{thread_id}` | Approve → resume graph |
| `POST` | `/api/admin/reject/{thread_id}` | Reject → resume graph |
| `GET`  | `/api/admin/pending` | List pending approvals |
| `GET`  | `/api/admin/all` | List all threads |
| `GET`  | `/api/health` | Health check |
| `GET`  | `/docs` | Swagger UI |

---

## State Persistence & Crash Recovery

Two layers of persistence ensure state survives restarts:

### Layer 1 — SQLite checkpointer (LangGraph)
- File: `./data/eidiko_checkpoint.db`
- Written automatically by LangGraph after every node completes
- Used to **resume the graph** after the HITL interrupt
- Stores full LangGraph state including message history

### Layer 2 — JSON snapshots (human-readable)
- Files: `./data/state_snapshots/<thread_id>.json`
- Written explicitly at the end of `request_node` and `execute_node`
- Human-readable; survives even if the SQLite DB is lost
- Used as fallback by the status API

**Recovery scenario:**
```
1. User submits request
2. request_node runs → saves snapshot + SQLite checkpoint
3. Server crashes before admin can approve
4. Server restarts
5. Admin calls POST /api/admin/approve/<thread_id>
6. FastAPI reads state from SQLite → update_state → invoke(None)
7. execute_node runs → saves final snapshot
✅ No data lost
```

---

## Enabling Real Email

1. Set `EMAIL_DRY_RUN=false` in `.env`
2. Configure SMTP settings:
   ```env
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_USER=youragent@gmail.com
   SMTP_PASS=xxxx-xxxx-xxxx-xxxx   # Gmail App Password
   ADMIN_EMAIL=admin@eidiko.com
   ```
3. For Gmail: enable 2FA → Settings → App Passwords → generate one

---

## Adding Real LLM Execution

In `graph.py`, find the `execute_node` function and replace the placeholder block:

```python
# With Claude (Anthropic)
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage

llm = ChatAnthropic(model="claude-opus-4-5")
response = llm.invoke([HumanMessage(content=user_request)])
result_text = response.content
```

```python
# With OpenAI
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="gpt-4o")
response = llm.invoke(user_request)
result_text = response.content
```

Install: `pip install langchain-anthropic` or `pip install langchain-openai`

---

## Production Deployment

```bash
# Using gunicorn + uvicorn workers
pip install gunicorn
gunicorn main:app -w 2 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8014

# Docker (add Dockerfile as needed)
docker build -t eidiko-agent .
docker run -p 8014:8014 -v ./data:/app/data --env-file .env eidiko-agent
```

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Agent framework | **LangGraph** 0.2.x |
| State persistence | **SQLite** (LangGraph checkpointer) + **JSON** snapshots |
| HITL mechanism | `interrupt_before=["execute_node"]` + `graph.update_state()` |
| API server | **FastAPI** + Uvicorn |
| Email | **smtplib** (dry-run or real SMTP) |
| UI | Vanilla HTML/CSS/JS (EIDIKO dark theme, Orbitron font) |
| Port | **8014** |
