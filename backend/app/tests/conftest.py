from __future__ import annotations

import os
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./notelink-test.db"
os.environ["JWT_SECRET"] = "test_secret_not_for_prod"
os.environ["MODEL_ROUTER_CONFIG"] = str(Path(__file__).resolve().parents[3] / "config" / "model-router.yaml")
os.environ["SILICONFLOW_API_KEY"] = "test_key_not_real"
os.environ["NOTELINK_MOCK_MODEL"] = "1"
os.environ["NOTELINK_MOCK_EXTERNAL_SERVICES"] = "1"
os.environ["NOTELINK_CELERY_EAGER"] = "1"
os.environ["KB_DATA_DIR"] = str(Path(__file__).resolve().parents[3] / "data" / "test-kbs")

from app.db.models import Base
from app.db.session import engine
from app.main import app


@pytest_asyncio.fixture(autouse=True)
async def reset_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as ac:
        yield ac


async def register_login(client: AsyncClient, username: str = "notelink_demo"):
    await client.post("/api/auth/register", json={"username": username, "name": "Demo", "password": "password123"})
    response = await client.post("/api/auth/login", json={"username": username, "password": "password123"})
    assert response.status_code == 200, response.text
    csrf = client.cookies.get("csrf_token")
    assert csrf
    return {"X-CSRF-Token": csrf}

