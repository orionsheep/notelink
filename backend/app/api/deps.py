from __future__ import annotations

from fastapi import Cookie, Depends, Header, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.security import comparable_now, decode_access_token
from app.db.models import AuthSession, KnowledgeBase, User
from app.db.session import get_db


async def current_user(
    notelink_access: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not notelink_access:
        raise ApiError("UNAUTHORIZED", "请先登录", 401)
    payload = decode_access_token(notelink_access)
    user_id = payload.get("sub")
    session_id = payload.get("sid")
    jti = payload.get("jti")
    if not user_id or not session_id:
        raise ApiError("UNAUTHORIZED", "登录态无效", 401)
    session = await db.get(AuthSession, session_id)
    if not session or session.user_id != user_id or session.revoked_at is not None:
        raise ApiError("UNAUTHORIZED", "登录态已失效", 401)
    if session.expires_at < comparable_now(session.expires_at):
        raise ApiError("UNAUTHORIZED", "登录态已过期", 401)
    if session.access_token_jti and session.access_token_jti != jti:
        raise ApiError("UNAUTHORIZED", "登录态已更新", 401)
    user = await db.get(User, user_id)
    if not user:
        raise ApiError("UNAUTHORIZED", "用户不存在", 401)
    return user


async def csrf_protect(
    request: Request,
    csrf_token_cookie: str | None = Cookie(default=None, alias="csrf_token"),
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> None:
    if request.method in {"POST", "PATCH", "DELETE"}:
        if not csrf_token_cookie or not x_csrf_token or csrf_token_cookie != x_csrf_token:
            raise ApiError("UNAUTHORIZED", "缺少或无效的 CSRF token", 403)


async def owned_kb(kb_id: str, user: User, db: AsyncSession) -> KnowledgeBase:
    result = await db.execute(select(KnowledgeBase).where(KnowledgeBase.id == kb_id))
    kb = result.scalar_one_or_none()
    if not kb:
        raise ApiError("NOT_FOUND", "知识库不存在", 404)
    if kb.user_id != user.id:
        raise ApiError("FORBIDDEN", "无权访问该知识库", 403)
    return kb


def set_csrf_cookie(response: Response, csrf_value: str) -> None:
    settings = get_settings()
    response.set_cookie(
        "csrf_token",
        csrf_value,
        httponly=False,
        samesite="lax",
        secure=settings.secure_cookies,
        path="/",
        max_age=settings.access_token_expire_minutes * 60,
    )


def set_auth_cookies(response: Response, access_token: str, csrf_value: str) -> None:
    settings = get_settings()
    max_age = settings.access_token_expire_minutes * 60
    response.set_cookie(
        "notelink_access",
        access_token,
        httponly=True,
        samesite="lax",
        secure=settings.secure_cookies,
        path="/",
        max_age=max_age,
    )
    set_csrf_cookie(response, csrf_value)


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie("notelink_access", path="/")
    response.delete_cookie("csrf_token", path="/")
