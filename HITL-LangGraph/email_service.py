"""
EIDIKO AI Agent - Email Notification Service
Sends HTML approval emails to the admin.
Set EMAIL_DRY_RUN=false and configure SMTP_* env vars for real emails.
"""
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import config

logger = logging.getLogger(__name__)


# ── HTML email template ───────────────────────────────────────────────────────

def _build_html(thread_id: str, user_request: str, approve_url: str, reject_url: str) -> str:
    short_id = thread_id[:8].upper()
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <style>
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background:#0d1117; color:#e6edf3; margin:0; padding:20px; }}
    .card {{ max-width:600px; margin:0 auto; background:#161b22; border:1px solid #30363d; border-radius:12px; overflow:hidden; }}
    .header {{ background:linear-gradient(135deg,#0f3460 0%,#00c4ff 100%); padding:28px 32px; }}
    .header h1 {{ margin:0; font-size:22px; letter-spacing:1px; }}
    .header p  {{ margin:4px 0 0; opacity:.8; font-size:13px; }}
    .body  {{ padding:28px 32px; }}
    .meta  {{ background:#0d1117; border:1px solid #21262d; border-radius:8px; padding:16px; margin-bottom:20px; }}
    .meta .label {{ font-size:11px; color:#8b949e; text-transform:uppercase; letter-spacing:.8px; }}
    .meta .value {{ font-size:15px; margin-top:4px; color:#e6edf3; }}
    .request-box {{ background:#0d1117; border-left:4px solid #00c4ff; border-radius:4px; padding:14px 16px; margin:16px 0 24px; font-style:italic; color:#c9d1d9; }}
    .btn-row {{ display:flex; gap:12px; margin-top:20px; }}
    .btn {{ display:inline-block; padding:13px 28px; border-radius:8px; text-decoration:none; font-weight:700; font-size:14px; letter-spacing:.5px; text-align:center; }}
    .btn-approve {{ background:#22c55e; color:#fff; }}
    .btn-reject  {{ background:#ef4444; color:#fff; }}
    .footer {{ background:#0d1117; border-top:1px solid #21262d; padding:14px 32px; font-size:12px; color:#6e7681; text-align:center; }}
  </style>
</head>
<body>
  <div class="card">
    <div class="header">
      <h1>🤖 EIDIKO AI Agent</h1>
      <p>Human-in-the-Loop Approval Required</p>
    </div>
    <div class="body">
      <div class="meta">
        <div class="label">Request ID</div>
        <div class="value">#{short_id}</div>
      </div>
      <div class="label" style="font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:.8px;">User Request</div>
      <div class="request-box">{user_request}</div>
      <p style="color:#8b949e;font-size:14px;margin:0 0 8px;">
        An AI agent task requires your authorization before execution.
        Please review the request and take action:
      </p>
      <div class="btn-row">
        <a href="{approve_url}" class="btn btn-approve">✅ Approve Execution</a>
        <a href="{reject_url}"  class="btn btn-reject" >❌ Reject Request</a>
      </div>
    </div>
    <div class="footer">EIDIKO Systems Integrators — AI Agent Platform &nbsp;|&nbsp; Thread: {thread_id}</div>
  </div>
</body>
</html>"""


def _build_text(thread_id: str, user_request: str, approve_url: str, reject_url: str) -> str:
    return (
        f"EIDIKO AI Agent — Approval Required\n"
        f"{'='*50}\n"
        f"Request ID : {thread_id[:8].upper()}\n"
        f"Full ID    : {thread_id}\n\n"
        f"User Request:\n  {user_request}\n\n"
        f"APPROVE : {approve_url}\n"
        f"REJECT  : {reject_url}\n"
        f"{'='*50}\n"
        f"EIDIKO Systems Integrators — AI Agent Platform"
    )


# ── Public API ─────────────────────────────────────────────────────────────────

def send_admin_email(
    thread_id: str,
    user_request: str,
    approve_url: str,
    reject_url: str,
) -> bool:
    """
    Send approval notification to admin.
    Returns True on success (or dry-run), False on SMTP failure.
    """
    subject  = f"[EIDIKO AI] ⏳ Approval Required — #{thread_id[:8].upper()}"
    html     = _build_html(thread_id, user_request, approve_url, reject_url)
    plain    = _build_text(thread_id, user_request, approve_url, reject_url)

    if config.EMAIL_DRY_RUN:
        _dry_run_log(thread_id, user_request, approve_url, reject_url)
        return True

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = f"{config.SENDER_NAME} <{config.SMTP_USER}>"
        msg["To"]      = config.ADMIN_EMAIL

        msg.attach(MIMEText(plain, "plain"))
        msg.attach(MIMEText(html,  "html"))

        with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=10) as srv:
            srv.ehlo()
            srv.starttls()
            srv.login(config.SMTP_USER, config.SMTP_PASS)
            srv.sendmail(config.SMTP_USER, config.ADMIN_EMAIL, msg.as_string())

        logger.info(f"✅ Email sent to {config.ADMIN_EMAIL} for thread {thread_id}")
        return True

    except Exception as exc:
        logger.error(f"❌ Email failed for thread {thread_id}: {exc}")
        return False


def _dry_run_log(thread_id: str, user_request: str, approve_url: str, reject_url: str):
    """Pretty-print email details to console when DRY_RUN is enabled."""
    sep = "=" * 65
    print(f"\n{sep}")
    print(f"  📧  EMAIL NOTIFICATION  [DRY RUN — set EMAIL_DRY_RUN=false]")
    print(sep)
    print(f"  To      : {config.ADMIN_EMAIL}")
    print(f"  Subject : [EIDIKO AI] Approval Required — #{thread_id[:8].upper()}")
    print(f"  Request : {user_request}")
    print()
    print(f"  ✅ APPROVE → POST  {approve_url}")
    print(f"     curl -X POST '{approve_url}' \\")
    print(f"          -H 'Content-Type: application/json' \\")
    print(f"          -d '{{\"note\": \"Looks good, approved!\"}}'")
    print()
    print(f"  ❌ REJECT  → POST  {reject_url}")
    print(f"     curl -X POST '{reject_url}' \\")
    print(f"          -H 'Content-Type: application/json' \\")
    print(f"          -d '{{\"note\": \"Not authorized\"}}'")
    print(sep + "\n")
    logger.info(f"[DRY RUN] Admin email logged to console for thread {thread_id}")
