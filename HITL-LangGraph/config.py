"""
EIDIKO AI Agent - Configuration
All settings loaded from environment / .env file
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── Application ──────────────────────────────────────────────────────────────
APP_NAME    = "EIDIKO AI Agent"
APP_VERSION = "1.0.0"
APP_PORT    = int(os.getenv("APP_PORT", "8014"))
BASE_URL    = os.getenv("BASE_URL", f"http://localhost:{APP_PORT}")

# ── Persistence ───────────────────────────────────────────────────────────────
DATA_DIR        = os.getenv("DATA_DIR", "./data")
DB_PATH         = os.path.join(DATA_DIR, "eidiko_checkpoint.db")
STATE_SNAPS_DIR = os.path.join(DATA_DIR, "state_snapshots")

# ── Email / SMTP ──────────────────────────────────────────────────────────────
SMTP_HOST     = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT     = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER     = os.getenv("SMTP_USER", "")
SMTP_PASS     = os.getenv("SMTP_PASS", "")
ADMIN_EMAIL   = os.getenv("ADMIN_EMAIL", "admin@eidiko.com")
SENDER_NAME   = os.getenv("SENDER_NAME", "EIDIKO AI Agent")

# DRY_RUN=true  → prints email to console instead of sending
EMAIL_DRY_RUN = os.getenv("EMAIL_DRY_RUN", "true").lower() == "true"
