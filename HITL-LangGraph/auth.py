"""
EIDIKO AI Agent — File-based Authentication
============================================
Users stored in  : ./data/users.json
Sessions stored  : ./data/sessions.json
Passwords hashed : PBKDF2-HMAC-SHA256 with random salt (built-in hashlib, no extra deps)
"""

import os
import json
import hashlib
import secrets
import logging
from datetime import datetime, timedelta
from typing import Optional

import config

logger = logging.getLogger(__name__)

USERS_FILE    = os.path.join(config.DATA_DIR, "users.json")
SESSIONS_FILE = os.path.join(config.DATA_DIR, "sessions.json")
SESSION_HOURS = 24


# ── File helpers ──────────────────────────────────────────────────────────────

def _load(path: str) -> dict:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        return {}
    try:
        with open(path) as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}

def _save(path: str, data: dict):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2, default=str)


# ── Password hashing ──────────────────────────────────────────────────────────

def _hash_password(password: str, salt: str) -> str:
    key = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 260_000
    )
    return key.hex()


# ── Public API ────────────────────────────────────────────────────────────────

def register_user(username: str, email: str, password: str, full_name: str = "") -> dict:
    """Register a new user. Returns {success, error?}."""
    username = username.strip().lower()
    email    = email.strip().lower()

    if len(username) < 3:
        return {"success": False, "error": "Username must be at least 3 characters."}
    if len(password) < 6:
        return {"success": False, "error": "Password must be at least 6 characters."}

    users = _load(USERS_FILE)

    if username in users:
        return {"success": False, "error": "Username already taken."}
    if any(u.get("email") == email for u in users.values()):
        return {"success": False, "error": "Email already registered."}

    salt   = secrets.token_hex(16)
    hashed = _hash_password(password, salt)

    users[username] = {
        "username":      username,
        "email":         email,
        "full_name":     full_name or username,
        "password_hash": hashed,
        "salt":          salt,
        "role":          "user",
        "created_at":    datetime.now().isoformat(),
    }
    _save(USERS_FILE, users)
    logger.info(f"✅ Registered new user: {username} <{email}>")
    return {"success": True, "username": username}


def login_user(username: str, password: str) -> dict:
    """Verify credentials and create a session token."""
    username = username.strip().lower()
    users    = _load(USERS_FILE)
    user     = users.get(username)

    # Also allow login by email
    if not user:
        user = next(
            (u for u in users.values() if u.get("email") == username), None
        )
        if user:
            username = user["username"]

    if not user:
        return {"success": False, "error": "Invalid username or password."}

    if _hash_password(password, user["salt"]) != user["password_hash"]:
        return {"success": False, "error": "Invalid username or password."}

    # Create session
    token    = secrets.token_urlsafe(40)
    sessions = _load(SESSIONS_FILE)
    sessions[token] = {
        "username":   username,
        "email":      user["email"],
        "full_name":  user.get("full_name", username),
        "role":       user.get("role", "user"),
        "created_at": datetime.now().isoformat(),
        "expires_at": (datetime.now() + timedelta(hours=SESSION_HOURS)).isoformat(),
    }
    _save(SESSIONS_FILE, sessions)
    logger.info(f"🔑 Login: {username}")

    return {
        "success":   True,
        "token":     token,
        "username":  username,
        "email":     user["email"],
        "full_name": user.get("full_name", username),
        "role":      user.get("role", "user"),
    }


def verify_session(token: str) -> Optional[dict]:
    """Return session data if token is valid and not expired, else None."""
    if not token:
        return None
    sessions = _load(SESSIONS_FILE)
    session  = sessions.get(token)
    if not session:
        return None
    if datetime.now() > datetime.fromisoformat(session["expires_at"]):
        sessions.pop(token, None)
        _save(SESSIONS_FILE, sessions)
        return None
    return session


def logout_user(token: str) -> bool:
    """Invalidate a session token."""
    sessions = _load(SESSIONS_FILE)
    if token in sessions:
        username = sessions[token].get("username")
        sessions.pop(token)
        _save(SESSIONS_FILE, sessions)
        logger.info(f"🚪 Logout: {username}")
        return True
    return False


def list_users() -> list:
    """Return all users (without password hashes) — for admin view."""
    users = _load(USERS_FILE)
    return [
        {k: v for k, v in u.items() if k not in ("password_hash", "salt")}
        for u in users.values()
    ]