"""Local user accounts (Phase 4). Stdlib only.

Passwords: PBKDF2-HMAC-SHA256, per-user random salt, 240k iterations.
No plaintext passwords, no secrets in code. This is a local/college-grade
account system: before a public deployment add HTTPS, rate limiting,
email verification and a managed session store. user_id=0 is the local
guest whose pre-auth data remains accessible in local mode.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
from datetime import datetime, timezone

from . import db

GUEST_USER_ID = 0
_ITERATIONS = 240_000
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")


def _hash(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt,
                               _ITERATIONS).hex()


def register(username: str, password: str, path=None) -> dict:
    username = (username or "").strip()
    if not _USERNAME_RE.match(username):
        raise ValueError("Username must be 3-32 chars: letters, digits, _ . -")
    if len(password or "") < 8:
        raise ValueError("Password must be at least 8 characters.")
    db.init_db(path)
    salt = os.urandom(16)
    try:
        with db.get_connection(path) as conn:
            cur = conn.execute(
                "INSERT INTO users (username,password_hash,salt,created_date) "
                "VALUES (?,?,?,?)",
                (username, _hash(password, salt), salt.hex(),
                 datetime.now(timezone.utc).isoformat()))
            uid = cur.lastrowid
    except Exception as exc:
        if "UNIQUE" in str(exc):
            raise ValueError("Username already taken.") from exc
        raise
    return {"id": uid, "username": username}


def authenticate(username: str, password: str, path=None) -> dict | None:
    db.init_db(path)
    with db.get_connection(path) as conn:
        row = conn.execute("SELECT * FROM users WHERE username=?",
                           ((username or "").strip(),)).fetchone()
    if not row:
        # Hash anyway to avoid trivial user-enumeration timing.
        _hash(password or "", b"\x00" * 16)
        return None
    candidate = _hash(password or "", bytes.fromhex(row["salt"]))
    if not hmac.compare_digest(candidate, row["password_hash"]):
        return None
    return {"id": row["id"], "username": row["username"]}


def list_users(path=None) -> list[dict]:
    db.init_db(path)
    with db.get_connection(path) as conn:
        return [dict(r) for r in conn.execute(
            "SELECT id,username,created_date FROM users ORDER BY id")]
