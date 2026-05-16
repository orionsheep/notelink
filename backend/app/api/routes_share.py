from __future__ import annotations

import io
import secrets
from datetime import timedelta

import qrcode
from fastapi import APIRouter, Cookie, Depends, Request, Response
from fastapi.responses import Response as RawResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import csrf_protect, current_user, owned_kb
from app.api.routes_graph import graph_payload
from app.api.routes_wiki import page_payload, page_summary, wiki_tree
from app.core.config import get_settings
from app.core.errors import ApiError, ok
from app.core.security import (
    comparable_now,
    create_share_access_token,
    decode_share_access_token,
    hash_ip,
    hash_password,
    new_id,
    now_utc,
    verify_password,
)
from app.db.models import KnowledgeBase, ShareLink, ShareNonce, SharePasswordFailure, User, WikiPage
from app.db.session import get_db
from app.schemas import ShareCreateIn, SharePasswordIn, SharePatchIn
from app.services.metrics_service import kb_stats
from app.services.semantic_wiki_service import is_source_like_page

router = APIRouter(tags=["share"])


def _share_public_url(share: ShareLink) -> str:
    return f"{get_settings().share_base_url.rstrip('/')}/share/{share.share_token}"


def _share_qr_url(share: ShareLink) -> str:
    return f"{get_settings().share_base_url.rstrip('/')}/api/share/{share.share_token}/qrcode"


@router.post("/kb/{kb_id}/share", dependencies=[Depends(csrf_protect)])
async def create_share(
    kb_id: str,
    payload: ShareCreateIn,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    kb = await owned_kb(kb_id, user, db)
    now = now_utc()
    share = ShareLink(
        id=new_id("share"),
        knowledge_base_id=kb.id,
        share_token="sh_" + secrets.token_urlsafe(24).replace("-", "_"),
        share_scope=payload.share_scope,
        title=payload.title or kb.title,
        theme=payload.theme,
        password_hash=hash_password(payload.password) if payload.password else None,
        expires_at=payload.expires_at,
        status="active",
        view_count=0,
        created_at=now,
        updated_at=now,
    )
    db.add(share)
    await db.commit()
    return ok(share_out(share))


@router.get("/kb/{kb_id}/share")
async def list_shares(kb_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await owned_kb(kb_id, user, db)
    rows = (await db.execute(select(ShareLink).where(ShareLink.knowledge_base_id == kb_id).order_by(ShareLink.created_at.desc()))).scalars().all()
    return ok([share_out(row) for row in rows])


@router.patch("/kb/{kb_id}/share/{share_id}", dependencies=[Depends(csrf_protect)])
async def update_share(
    kb_id: str,
    share_id: str,
    payload: SharePatchIn,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    await owned_kb(kb_id, user, db)
    share = await db.get(ShareLink, share_id)
    if not share or share.knowledge_base_id != kb_id:
        raise ApiError("NOT_FOUND", "分享不存在", 404)
    data = payload.model_dump(exclude_unset=True)
    if "password" in data:
        share.password_hash = hash_password(data.pop("password")) if payload.password else None
    for key, value in data.items():
        setattr(share, key, value)
    share.updated_at = now_utc()
    await db.commit()
    return ok(share_out(share))


@router.post("/kb/{kb_id}/share/{share_id}/disable", dependencies=[Depends(csrf_protect)])
async def disable_share(kb_id: str, share_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await owned_kb(kb_id, user, db)
    share = await db.get(ShareLink, share_id)
    if not share or share.knowledge_base_id != kb_id:
        raise ApiError("NOT_FOUND", "分享不存在", 404)
    share.status = "disabled"
    share.disabled_at = now_utc()
    share.updated_at = now_utc()
    await db.commit()
    return ok(share_out(share))


@router.delete("/kb/{kb_id}/share/{share_id}", dependencies=[Depends(csrf_protect)])
async def delete_share(kb_id: str, share_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await owned_kb(kb_id, user, db)
    share = await db.get(ShareLink, share_id)
    if not share or share.knowledge_base_id != kb_id:
        raise ApiError("NOT_FOUND", "分享不存在", 404)
    await db.delete(share)
    await db.commit()
    return ok({"deleted": True})


@router.get("/kb/{kb_id}/share/{share_id}/stats")
async def share_stats(kb_id: str, share_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)):
    await owned_kb(kb_id, user, db)
    share = await db.get(ShareLink, share_id)
    if not share or share.knowledge_base_id != kb_id:
        raise ApiError("NOT_FOUND", "分享不存在", 404)
    return ok(
        {
            "view_count": share.view_count,
            "first_viewed_at": share.first_viewed_at.isoformat() if share.first_viewed_at else None,
            "last_viewed_at": share.last_viewed_at.isoformat() if share.last_viewed_at else None,
        }
    )


@router.get("/share/{share_token}")
async def get_share(
    share_token: str,
    request: Request,
    share_access: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    share = await _get_share_or_error(db, share_token)
    if share.password_hash:
        if not _share_cookie_ok(share_token, share_access):
            nonce = await _create_nonce(db, share_token)
            await db.commit()
            raise ApiError("PASSWORD_REQUIRED", "分享链接需要密码验证", 403, {"share_nonce": nonce})
    await _record_view(db, share)
    kb = await db.get(KnowledgeBase, share.knowledge_base_id)
    pages = (
        await db.execute(select(WikiPage).where(WikiPage.knowledge_base_id == share.knowledge_base_id, WikiPage.page_type != "source"))
    ).scalars().all()
    pages = [page for page in pages if not is_source_like_page(page)]
    graph = await graph_payload(db, share.knowledge_base_id)
    stats = await kb_stats(db, share.knowledge_base_id)
    await db.commit()
    summaries = [page_summary(page) for page in pages]
    return ok(
        {
            "share": public_share(share),
            "knowledge_base": {
                "id": kb.id if kb else share.knowledge_base_id,
                "title": kb.title if kb else share.title,
                "description": kb.description if kb else None,
                "stats": stats.model_dump(),
            },
            "wiki_index": {
                "root_path": f"data/kbs/{share.knowledge_base_id}",
                "pages": summaries,
                "tree": wiki_tree(summaries),
            },
            "graph": graph,
        }
    )


@router.get("/share/{share_token}/wiki/pages/{page_id}")
async def get_share_wiki_page(
    share_token: str,
    page_id: str,
    share_access: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    share = await _get_share_or_error(db, share_token)
    if share.password_hash and not _share_cookie_ok(share_token, share_access):
        raise ApiError("PASSWORD_REQUIRED", "分享链接需要密码验证", 403)
    page = await db.get(WikiPage, page_id)
    if (
        not page
        or page.knowledge_base_id != share.knowledge_base_id
        or page.page_type == "source"
        or is_source_like_page(page)
    ):
        raise ApiError("NOT_FOUND", "Wiki 页面不存在", 404)
    return ok(await page_payload(db, page))


@router.get("/share/{share_token}/graph")
async def get_share_graph(
    share_token: str,
    mode: str = "global",
    q: str | None = None,
    center_node_id: str | None = None,
    center_wiki_page_id: str | None = None,
    depth: int = 1,
    limit_nodes: int = 500,
    limit_edges: int = 2000,
    min_confidence: float = 0.45,
    share_access: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    share = await _get_share_or_error(db, share_token)
    if share.password_hash and not _share_cookie_ok(share_token, share_access):
        raise ApiError("PASSWORD_REQUIRED", "分享链接需要密码验证", 403)
    return ok(
        await graph_payload(
            db,
            share.knowledge_base_id,
            mode,
            q,
            center_node_id,
            depth,
            limit_nodes,
            limit_edges,
            min_confidence,
            center_wiki_page_id=center_wiki_page_id,
        )
    )


@router.post("/share/{share_token}/verify-password")
async def verify_share_password(
    share_token: str,
    payload: SharePasswordIn,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    share = await _get_share_or_error(db, share_token, hide_password_error=True)
    await _verify_nonce(db, share_token, payload.share_nonce)
    ip_hash_value = hash_ip(request.client.host if request.client else None)
    await _check_rate_limit(db, share_token, ip_hash_value)
    if not share.password_hash or not verify_password(payload.password, share.password_hash):
        await _record_failure(db, share_token, ip_hash_value)
        await db.commit()
        raise ApiError("UNAUTHORIZED", "密码错误或访问受限", 401)
    token = create_share_access_token(share_token)
    response.set_cookie(
        "share_access",
        token,
        httponly=True,
        samesite="lax",
        secure=get_settings().secure_cookies,
        path="/",
        max_age=86400,
    )
    await db.commit()
    return ok({"verified": True, "expires_in": 86400})


@router.get("/share/{share_token}/qrcode")
async def qrcode_png(share_token: str, db: AsyncSession = Depends(get_db)):
    share = await _get_share_or_error(db, share_token)
    image = qrcode.make(_share_public_url(share))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return RawResponse(content=buffer.getvalue(), media_type="image/png")


async def _get_share_or_error(db: AsyncSession, share_token: str, hide_password_error: bool = False) -> ShareLink:
    row = (await db.execute(select(ShareLink).where(ShareLink.share_token == share_token))).scalar_one_or_none()
    if not row:
        if hide_password_error:
            raise ApiError("UNAUTHORIZED", "密码错误或访问受限", 401)
        raise ApiError("NOT_FOUND", "分享不存在", 404)
    if row.status == "disabled":
        raise ApiError("SHARE_DISABLED", "分享链接已关闭", 410)
    if row.expires_at and row.expires_at < comparable_now(row.expires_at):
        raise ApiError("SHARE_EXPIRED", "分享链接已过期", 410)
    return row


async def _record_view(db: AsyncSession, share: ShareLink) -> None:
    now = now_utc()
    share.view_count += 1
    share.first_viewed_at = share.first_viewed_at or now
    share.last_viewed_at = now
    share.updated_at = now


async def _create_nonce(db: AsyncSession, share_token: str) -> str:
    now = now_utc()
    nonce = secrets.token_urlsafe(32)
    db.add(
        ShareNonce(
            id=new_id("snonce"),
            share_token=share_token,
            nonce=nonce,
            expires_at=now + timedelta(minutes=10),
            created_at=now,
        )
    )
    return nonce


async def _verify_nonce(db: AsyncSession, share_token: str, nonce: str) -> None:
    row = (await db.execute(select(ShareNonce).where(ShareNonce.share_token == share_token, ShareNonce.nonce == nonce))).scalar_one_or_none()
    if not row or row.used_at is not None or row.expires_at < comparable_now(row.expires_at):
        raise ApiError("SHARE_NONCE_INVALID", "分享密码校验凭证无效或已过期", 403)
    row.used_at = now_utc()


async def _check_rate_limit(db: AsyncSession, share_token: str, ip_hash_value: str) -> None:
    row = (
        await db.execute(
            select(SharePasswordFailure).where(
                SharePasswordFailure.share_token == share_token,
                SharePasswordFailure.ip_hash == ip_hash_value,
            )
        )
    ).scalar_one_or_none()
    now = now_utc()
    if row and row.locked_until and row.locked_until > comparable_now(row.locked_until):
        raise ApiError("RATE_LIMITED", "请求过于频繁，请稍后再试", 429)
    global_row = (
        await db.execute(
            select(SharePasswordFailure).where(
                SharePasswordFailure.share_token == share_token,
                SharePasswordFailure.ip_hash == "__global__",
            )
        )
    ).scalar_one_or_none()
    if global_row:
        if global_row.locked_until and global_row.locked_until > comparable_now(global_row.locked_until):
            raise ApiError("RATE_LIMITED", "请求过于频繁，请稍后再试", 429)
        threshold = now - timedelta(hours=1)
        if global_row.window_started_at < (threshold.replace(tzinfo=None) if global_row.window_started_at.tzinfo is None else threshold):
            global_row.window_started_at = now
            global_row.window_failures = 0
            global_row.consecutive_failures = 0
    global_failures = int(global_row.window_failures if global_row else 0)
    if global_failures >= 100:
        if global_row:
            global_row.locked_until = now + timedelta(minutes=15)
        raise ApiError("RATE_LIMITED", "请求过于频繁，请稍后再试", 429)


async def _record_failure(db: AsyncSession, share_token: str, ip_hash_value: str) -> None:
    now = now_utc()
    row = (
        await db.execute(
            select(SharePasswordFailure).where(
                SharePasswordFailure.share_token == share_token,
                SharePasswordFailure.ip_hash == ip_hash_value,
            )
        )
    ).scalar_one_or_none()
    if not row:
        row = SharePasswordFailure(
            id=new_id("spf"),
            share_token=share_token,
            ip_hash=ip_hash_value,
            consecutive_failures=0,
            window_failures=0,
            window_started_at=now,
            created_at=now,
            updated_at=now,
        )
        db.add(row)
    threshold = now - timedelta(hours=1)
    if row.window_started_at < (threshold.replace(tzinfo=None) if row.window_started_at.tzinfo is None else threshold):
        row.window_started_at = now
        row.window_failures = 0
    row.consecutive_failures += 1
    row.window_failures += 1
    row.updated_at = now
    if row.consecutive_failures >= 5:
        row.locked_until = now + timedelta(minutes=15)
    global_row = (
        await db.execute(
            select(SharePasswordFailure).where(
                SharePasswordFailure.share_token == share_token,
                SharePasswordFailure.ip_hash == "__global__",
            )
        )
    ).scalar_one_or_none()
    if not global_row:
        global_row = SharePasswordFailure(
            id=new_id("spf"),
            share_token=share_token,
            ip_hash="__global__",
            consecutive_failures=0,
            window_failures=0,
            window_started_at=now,
            created_at=now,
            updated_at=now,
        )
        db.add(global_row)
    threshold = now - timedelta(hours=1)
    if global_row.window_started_at < (threshold.replace(tzinfo=None) if global_row.window_started_at.tzinfo is None else threshold):
        global_row.window_started_at = now
        global_row.window_failures = 0
        global_row.consecutive_failures = 0
    global_row.window_failures += 1
    global_row.consecutive_failures += 1
    global_row.updated_at = now
    if global_row.window_failures >= 100:
        global_row.locked_until = now + timedelta(minutes=15)


def _share_cookie_ok(share_token: str, cookie_value: str | None) -> bool:
    if not cookie_value:
        return False
    try:
        payload = decode_share_access_token(cookie_value)
    except ApiError:
        return False
    return payload.get("share") == share_token


def share_out(share: ShareLink) -> dict:
    return {
        "id": share.id,
        "knowledge_base_id": share.knowledge_base_id,
        "share_token": share.share_token,
        "share_url": _share_public_url(share),
        "share_path": f"/share/{share.share_token}",
        "qr_code_url": _share_qr_url(share),
        "qr_code_path": f"/api/share/{share.share_token}/qrcode",
        "share_scope": share.share_scope,
        "theme": share.theme,
        "has_password": bool(share.password_hash),
        "expires_at": share.expires_at.isoformat() if share.expires_at else None,
        "status": share.status,
        "view_count": share.view_count,
        "first_viewed_at": share.first_viewed_at.isoformat() if share.first_viewed_at else None,
        "last_viewed_at": share.last_viewed_at.isoformat() if share.last_viewed_at else None,
    }


def public_share(share: ShareLink) -> dict:
    data = share_out(share)
    data.pop("knowledge_base_id", None)
    return data
