from __future__ import annotations

import secrets
import time
from datetime import datetime, timedelta, timezone

from app import db
from app.errors import AppError

_fails: dict[str, dict] = {}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def login(password: str, expected: str, client_ip: str) -> dict:
    record = _fails.get(client_ip)
    if record and record["count"] >= 5 and time.time() - record["ts"] < 60:
        raise AppError(429, "密码连错太多次，歇一分钟再来")
    if not secrets.compare_digest(password, expected):
        if not record or time.time() - record["ts"] >= 60:
            _fails[client_ip] = {"count": 1, "ts": time.time()}
        else:
            record["count"] += 1
            record["ts"] = time.time()
        raise AppError(401, "口令不对，后厨不让进")
    _fails.pop(client_ip, None)
    token = secrets.token_urlsafe(32)
    expires = _utcnow() + timedelta(days=7)
    stamp = expires.isoformat(timespec="seconds")
    db.execute("INSERT INTO sessions (token, expires_at) VALUES (?, ?)", (token, stamp))
    return {"token": token, "expires_at": stamp}


def require_token(authorization: str | None) -> None:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError(401, "先去后厨门口报个到")
    token = authorization.split(" ", 1)[1].strip()
    row = db.query_one("SELECT expires_at FROM sessions WHERE token = ?", (token,))
    if not row:
        raise AppError(401, "登录状态失效了，再报一次到")
    expires = datetime.fromisoformat(row["expires_at"])
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < _utcnow():
        db.execute("DELETE FROM sessions WHERE token = ?", (token,))
        raise AppError(401, "登录过期了，再报一次到")
