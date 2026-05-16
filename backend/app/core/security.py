from __future__ import annotations

import secrets
import uuid
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from jose import JWTError, jwt

from app.core.config import get_settings
from app.core.errors import ApiError

ALGORITHM = "HS256"
password_hasher = PasswordHasher()


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def comparable_now(value: datetime | None = None) -> datetime:
    now = now_utc()
    if value is not None and value.tzinfo is None:
        return now.replace(tzinfo=None)
    return now


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex}"


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def create_access_token(user_id: str, session_id: str, expires_minutes: int | None = None) -> tuple[str, str, datetime]:
    settings = get_settings()
    expires = now_utc() + timedelta(minutes=expires_minutes or settings.access_token_expire_minutes)
    jti = new_id("jti")
    payload: dict[str, Any] = {"sub": user_id, "sid": session_id, "jti": jti, "exp": expires}
    token = jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)
    return token, jti, expires


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise ApiError("UNAUTHORIZED", "登录态无效或已过期", 401) from exc


def create_share_access_token(share_token: str, expires_seconds: int = 86400) -> str:
    expires = now_utc() + timedelta(seconds=expires_seconds)
    return jwt.encode({"share": share_token, "exp": expires}, get_settings().jwt_secret, algorithm=ALGORITHM)


def decode_share_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM])
    except JWTError as exc:
        raise ApiError("PASSWORD_REQUIRED", "分享链接需要密码验证", 403) from exc


def csrf_token() -> str:
    return secrets.token_urlsafe(32)


def hash_ip(ip: str | None) -> str:
    raw = (ip or "unknown").encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def mask_secret(value: str | None) -> str:
    if not value:
        return "<missing>"
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}{'*' * max(4, len(value) - 8)}{value[-4:]}"
