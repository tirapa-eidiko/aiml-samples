"""
EIDIKO AI Agent — LangGraph Definition
=======================================

Graph topology:
  [START] → request_node → [INTERRUPT] → execute_node → [END]

State persistence (two layers):
  1. SQLite checkpointer  → ./data/eidiko_checkpoint.db   (LangGraph internal)
  2. JSON snapshots        → ./data/state_snapshots/<thread_id>.json  (human-readable)

HITL flow:
  invoke(initial_state)  → request_node runs → pauses before execute_node
  update_state(approval) → invoke(None)       → execute_node runs → END
"""

import os
import json
import sqlite3
import logging
import operator
from datetime import datetime
from typing import Annotated, Optional, TypedDict

from langgraph.graph import StateGraph, END

# ── Checkpointer import (separate package in LangGraph 0.2+) ─────────────────
# Install: pip install langgraph-checkpoint-sqlite
try:
    from langgraph.checkpoint.sqlite import SqliteSaver
    _USE_SQLITE = True
except ModuleNotFoundError:
    from langgraph.checkpoint.memory import MemorySaver
    _USE_SQLITE = False

import config
from email_service import send_admin_email

# ── Anthropic LLM ─────────────────────────────────────────────────────────────
try:
    from langchain_anthropic import ChatAnthropic
    from langchain_core.messages import HumanMessage, SystemMessage
    _LLM_AVAILABLE = True
except ImportError:
    _LLM_AVAILABLE = False

def _get_llm():
    """Return a Claude instance. Raises clear error if not configured."""
    if not _LLM_AVAILABLE:
        raise RuntimeError("langchain-anthropic not installed. Run: pip install langchain-anthropic")
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY not set in .env")
    return ChatAnthropic(
        model="claude-sonnet-4-5",
        api_key=api_key,
        max_tokens=2048,
    )

logger = logging.getLogger(__name__)


# ── State schema ──────────────────────────────────────────────────────────────

class AgentState(TypedDict):
    thread_id:        str
    user_request:     str
    email_sent:       bool
    admin_approved:   Optional[bool]
    admin_note:       Optional[str]
    execution_result: Optional[str]
    messages:         Annotated[list[str], operator.add]
    status:           str
    created_at:       str
    updated_at:       str


# ── JSON snapshot helpers ─────────────────────────────────────────────────────

def _save_snapshot(thread_id: str, patch: dict) -> str:
    """Merge patch into per-thread JSON file (human-readable backup)."""
    os.makedirs(config.STATE_SNAPS_DIR, exist_ok=True)
    path = os.path.join(config.STATE_SNAPS_DIR, f"{thread_id}.json")

    existing: dict = {}
    if os.path.exists(path):
        try:
            with open(path, "r") as fh:
                existing = json.load(fh)
        except (json.JSONDecodeError, OSError):
            pass

    existing.update(patch)
    existing["thread_id"] = thread_id
    existing["snapshot_updated_at"] = datetime.now().isoformat()

    with open(path, "w") as fh:
        json.dump(existing, fh, indent=2, default=str)

    logger.info(f"📁 Snapshot saved → {path}")
    return path


def load_snapshot(thread_id: str) -> Optional[dict]:
    path = os.path.join(config.STATE_SNAPS_DIR, f"{thread_id}.json")
    if not os.path.exists(path):
        return None
    with open(path, "r") as fh:
        return json.load(fh)


def list_snapshots(status_filter: Optional[str] = None) -> list[dict]:
    if not os.path.exists(config.STATE_SNAPS_DIR):
        return []
    results = []
    for fname in os.listdir(config.STATE_SNAPS_DIR):
        if not fname.endswith(".json"):
            continue
        try:
            with open(os.path.join(config.STATE_SNAPS_DIR, fname)) as fh:
                data = json.load(fh)
            if status_filter is None or data.get("status") == status_filter:
                results.append(data)
        except (json.JSONDecodeError, OSError):
            continue
    return sorted(results, key=lambda x: x.get("snapshot_updated_at", ""), reverse=True)


# ── Node 1: request_node ──────────────────────────────────────────────────────

def request_node(state: AgentState) -> dict:
    """
    NODE 1 — Receive user request, notify admin via email, save state to file.
    After this node the graph INTERRUPTS (interrupt_before execute_node).
    The LangGraph checkpointer saves full graph state to SQLite automatically.
    We also write a human-readable JSON snapshot for observability/recovery.
    """
    thread_id    = state["thread_id"]
    user_request = state["user_request"]
    now          = datetime.now().isoformat()

    logger.info(f"[request_node] thread={thread_id[:8]} | '{user_request[:60]}'")

    approve_url = f"{config.BASE_URL}/api/admin/approve/{thread_id}"
    reject_url  = f"{config.BASE_URL}/api/admin/reject/{thread_id}"

    email_sent = send_admin_email(
        thread_id    = thread_id,
        user_request = user_request,
        approve_url  = approve_url,
        reject_url   = reject_url,
    )

    # ✅ Write JSON snapshot BEFORE interrupt so state survives a crash
    _save_snapshot(thread_id, {
        "status":                    "awaiting_approval",
        "user_request":              user_request,
        "email_sent":                email_sent,
        "created_at":                state.get("created_at", now),
        "request_node_completed_at": now,
        "last_node":                 "request_node",
        "approve_url":               approve_url,
        "reject_url":                reject_url,
    })

    return {
        "email_sent": email_sent,
        "status":     "awaiting_approval",
        "updated_at": now,
        "messages": [
            f"📥 Request received: {user_request}",
            f"📧 Admin notified {'successfully' if email_sent else '(dry-run)'}.",
            "⏳ Waiting for admin approval...",
        ],
    }


# ── Node 2: execute_node ──────────────────────────────────────────────────────

def execute_node(state: AgentState) -> dict:
    """
    NODE 2 — Execute the approved task (or handle rejection).
    Only reached after admin calls /api/admin/approve or /api/admin/reject.
    """
    thread_id    = state["thread_id"]
    user_request = state["user_request"]
    approved     = state.get("admin_approved")
    admin_note   = state.get("admin_note") or "No note provided"
    now          = datetime.now().isoformat()

    logger.info(f"[execute_node] thread={thread_id[:8]} | approved={approved}")

    # ── Rejection branch ──────────────────────────────────────────────────────
    if approved is False:
        _save_snapshot(thread_id, {
            "status":      "rejected",
            "admin_note":  admin_note,
            "rejected_at": now,
            "last_node":   "execute_node",
        })
        return {
            "status":           "rejected",
            "execution_result": f"Request rejected. Reason: {admin_note}",
            "updated_at":       now,
            "messages": [
                "❌ Request REJECTED by admin.",
                f"   Reason: {admin_note}",
            ],
        }

    # ── Approval branch ───────────────────────────────────────────────────────
    # ════════════════════════════════════════════════════════════════════
    # INTEGRATION POINT — replace this block with real LLM / tool calls:
    #
    #   from langchain_anthropic import ChatAnthropic
    #   from langchain_core.messages import HumanMessage
    #   llm = ChatAnthropic(model="claude-opus-4-5")
    #   response = llm.invoke([HumanMessage(content=user_request)])
    #   result_text = response.content
    #
    # ════════════════════════════════════════════════════════════════════
    result_text = (
        f"Task executed successfully!\n\n"
        f"  Request : {user_request}\n"
        f"  Approved: {admin_note}\n"
        f"  Node    : execute_node\n"
        f"  Time    : {now}"
    )

    _save_snapshot(thread_id, {
        "status":           "completed",
        "admin_note":       admin_note,
        "execution_result": result_text,
        "completed_at":     now,
        "last_node":        "execute_node",
    })

    return {
        "status":           "completed",
        "execution_result": result_text,
        "updated_at":       now,
        "messages": [
            f"✅ APPROVED — {admin_note}",
            f"🚀 Execution complete:\n{result_text}",
        ],
    }


# ── Graph builder ─────────────────────────────────────────────────────────────

def build_graph():
    os.makedirs(config.DATA_DIR, exist_ok=True)

    # Pick checkpointer
    if _USE_SQLITE:
        conn         = sqlite3.connect(config.DB_PATH, check_same_thread=False)
        checkpointer = SqliteSaver(conn)
        cp_label     = f"SqliteSaver → {config.DB_PATH}"
    else:
        checkpointer = MemorySaver()
        cp_label     = "MemorySaver (in-memory) — run: pip install langgraph-checkpoint-sqlite"

    # Build graph
    builder = StateGraph(AgentState)
    builder.add_node("request_node", request_node)
    builder.add_node("execute_node", execute_node)
    builder.set_entry_point("request_node")
    builder.add_edge("request_node", "execute_node")
    builder.add_edge("execute_node", END)

    graph = builder.compile(
        checkpointer     = checkpointer,
        interrupt_before = ["execute_node"],  # ← HITL gate
    )

    logger.info(
        f"✅ LangGraph compiled | {cp_label} | "
        f"HITL: interrupt_before execute_node"
    )
    return graph


# Module-level singleton imported by main.py
agent_graph = build_graph()