from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, new_id, now_utc
from app.db.models import User

DEMO_USERNAME = "notelink_demo"
DEMO_PASSWORD = "password123"
DEMO_NAME = "NoteLink Demo"


async def ensure_demo_user(db: AsyncSession, *, reset_password: bool = False) -> None:
    result = await db.execute(select(User).where(User.username == DEMO_USERNAME))
    user = result.scalar_one_or_none()
    if user:
        if reset_password:
            user.name = DEMO_NAME
            user.password_hash = hash_password(DEMO_PASSWORD)
            user.updated_at = now_utc()
            await db.commit()
        return

    now = now_utc()
    db.add(
        User(
            id=new_id("user"),
            username=DEMO_USERNAME,
            name=DEMO_NAME,
            password_hash=hash_password(DEMO_PASSWORD),
            created_at=now,
            updated_at=now,
        )
    )
    await db.commit()
