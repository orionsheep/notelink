from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import clear_auth_cookies, csrf_protect, current_user, set_auth_cookies, set_csrf_cookie
from app.core.errors import ApiError, ok
from app.core.security import create_access_token, csrf_token, hash_password, new_id, now_utc, verify_password
from app.db.models import AuthSession, User
from app.db.session import get_db
from app.schemas import LoginIn, RegisterIn, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def user_out(user: User) -> dict:
    return UserOut(id=user.id, username=user.username, name=user.name).model_dump()


@router.post("/register")
async def register(payload: RegisterIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    if not re.fullmatch(r"[A-Za-z0-9_@.+-]{3,32}", payload.username):
        raise ApiError("VALIDATION_ERROR", "用户名只允许字母、数字、下划线、短横线、@和.")
    existing = await db.execute(select(User).where(User.username == payload.username))
    if existing.scalar_one_or_none():
        raise ApiError("VALIDATION_ERROR", "用户名已存在")
    now = now_utc()
    user = User(
        id=new_id("user"),
        username=payload.username,
        name=payload.name,
        password_hash=hash_password(payload.password),
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    # Auto-login after registration
    session = AuthSession(
        id=new_id("sess"),
        user_id=user.id,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
        expires_at=now,
        created_at=now,
        updated_at=now,
    )
    access_token, jti, expires = create_access_token(user.id, session.id)
    session.expires_at = expires
    session.access_token_jti = jti
    db.add(session)
    await db.commit()
    set_auth_cookies(response, access_token, csrf_token())
    return ok(user_out(user))


@router.post("/login")
async def login(payload: LoginIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.username == payload.username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise ApiError("UNAUTHORIZED", "用户名或密码错误", 401)
    now = now_utc()
    session = AuthSession(
        id=new_id("sess"),
        user_id=user.id,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
        expires_at=now,
        created_at=now,
        updated_at=now,
    )
    access_token, jti, expires = create_access_token(user.id, session.id)
    session.expires_at = expires
    session.access_token_jti = jti
    user.last_login_at = now
    user.updated_at = now
    db.add(session)
    await db.commit()
    set_auth_cookies(response, access_token, csrf_token())
    return ok({"user": user_out(user)})


@router.get("/csrf")
async def csrf(response: Response):
    value = csrf_token()
    set_csrf_cookie(response, value)
    return ok({"csrf_token": value})


@router.get("/me")
async def me(user: User = Depends(current_user)):
    return ok(user_out(user))


@router.post("/logout", dependencies=[Depends(csrf_protect)])
async def logout(
    response: Response,
    notelink_access: str | None = None,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    # Cookie decoding is done in current_user; revoke the newest live session for this user.
    result = await db.execute(
        select(AuthSession)
        .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
        .order_by(AuthSession.created_at.desc())
    )
    session = result.scalar_one_or_none()
    if session:
        session.revoked_at = now_utc()
        session.updated_at = now_utc()
        await db.commit()
    clear_auth_cookies(response)
    return ok({"ok": True})
