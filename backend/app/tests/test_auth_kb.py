from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.tests.conftest import register_login


@pytest.mark.asyncio
async def test_register_login_kb_crud_and_csrf(client):
    response = await client.get("/api/kb")
    assert response.status_code == 401

    headers = await register_login(client)
    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["data"]["username"] == "notelink_demo"

    no_csrf = await client.post("/api/kb", json={"title": "Bad"})
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "UNAUTHORIZED"

    created = await client.post(
        "/api/kb",
        json={"title": "NoteLink 大创项目资料", "description": "Demo KB", "tags": ["demo"], "color": "#1f6feb"},
        headers=headers,
    )
    assert created.status_code == 200, created.text
    kb = created.json()["data"]
    assert kb["stats"]["document_count"] == 0

    listed = await client.get("/api/kb")
    assert listed.status_code == 200
    assert len(listed.json()["data"]) == 1


@pytest.mark.asyncio
async def test_invalid_and_duplicate_username(client):
    bad = await client.post("/api/auth/register", json={"username": "中文 user", "name": "Bad", "password": "password123"})
    assert bad.status_code == 400
    ok = await client.post("/api/auth/register", json={"username": "abc_123", "name": "OK", "password": "password123"})
    assert ok.status_code == 200
    dup = await client.post("/api/auth/register", json={"username": "abc_123", "name": "OK", "password": "password123"})
    assert dup.status_code == 400


@pytest.mark.asyncio
async def test_cross_user_private_context_isolation():
    async with (
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as owner,
        AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as intruder,
    ):
        owner_headers = await register_login(owner, username="owner_user")
        intruder_headers = await register_login(intruder, username="intruder_user")

        created = await owner.post("/api/kb", json={"title": "Owner KB"}, headers=owner_headers)
        assert created.status_code == 200, created.text
        kb_id = created.json()["data"]["id"]

        listed = await intruder.get("/api/kb")
        assert listed.status_code == 200
        assert listed.json()["data"] == []

        for method, url, kwargs in [
            ("get", f"/api/kb/{kb_id}", {}),
            ("get", f"/api/kb/{kb_id}/wiki", {}),
            ("get", f"/api/kb/{kb_id}/graph", {}),
            ("get", f"/api/kb/{kb_id}/metrics", {}),
            ("post", f"/api/kb/{kb_id}/qa", {"json": {"question": "这份资料讲了什么？"}, "headers": intruder_headers}),
            ("post", f"/api/kb/{kb_id}/wiki/compile", {"json": {"mode": "full"}, "headers": intruder_headers}),
        ]:
            response = await getattr(intruder, method)(url, **kwargs)
            assert response.status_code == 403, f"{method.upper()} {url}: {response.text}"
