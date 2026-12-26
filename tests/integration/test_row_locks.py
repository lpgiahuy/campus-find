"""Khóa dòng không gây deadlock với khóa ngoại nhưng vẫn chặn sửa đồng thời.

Cần nhiều kết nối thấy dữ liệu của nhau nên phải commit; dùng schema riêng rồi xóa
để DB test vẫn trống cho test_migration.
"""

import asyncio
import os
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.models import Category, FoundReport, Location, LostReport, User
from app.modules.claims.repository import ClaimRepository
from app.modules.matching.repository import MatchingRepository
from app.modules.reports.repository import FoundReportRepository, LostReportRepository

TEST_URL = os.getenv("TEST_DATABASE_URL")
needs_db = pytest.mark.skipif(
    not TEST_URL, reason="Set TEST_DATABASE_URL to a dedicated PostgreSQL database"
)
T = datetime(2026, 11, 10, 9, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    "repo", [LostReportRepository, FoundReportRepository, ClaimRepository]
)
def test_lock_statement_uses_no_key_update(repo):
    stmt = repo(None)._lock_statement(uuid.uuid4())
    assert "FOR NO KEY UPDATE" in str(stmt.compile(dialect=postgresql.dialect()))


@pytest.fixture
async def env():
    schema = f"test_locks_{uuid.uuid4().hex}"
    engine = create_async_engine(
        TEST_URL, connect_args={"server_settings": {"search_path": schema}}
    )
    try:
        async with engine.begin() as conn:
            await conn.execute(text(f"CREATE SCHEMA {schema}"))
            await conn.run_sync(Base.metadata.create_all)
        maker = async_sessionmaker(engine, expire_on_commit=False)
        async with maker() as session:
            user = User(
                id=uuid.uuid4(), email="a@uit.test", password_hash="x", full_name="a"
            )
            cat = Category(id=uuid.uuid4(), name="X")
            loc = Location(id=uuid.uuid4(), name="Thư viện")
            session.add_all([user, cat, loc])
            await session.flush()
            common = {
                "user_id": user.id,
                "category_id": cat.id,
                "location_id": loc.id,
                "item_name": "ví",
            }
            lost = LostReport(id=uuid.uuid4(), lost_at=T, **common)
            found = FoundReport(id=uuid.uuid4(), found_at=T, **common)
            session.add_all([lost, found])
            await session.commit()
        yield maker, lost.id, found.id
    finally:
        async with engine.begin() as conn:
            await conn.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE"))
        await engine.dispose()


@needs_db
async def test_approve_and_matching_do_not_deadlock(env):
    """Duyệt claim khóa tin nhặt → tin mất; matching khóa tin mất → (FK) tin nhặt."""
    maker, lost_id, found_id = env
    row = {
        "lost_report_id": lost_id,
        "found_report_id": found_id,
        "score": 90,
        "score_breakdown": {},
        "algorithm_version": "test",
        "lost_notified_at": None,
        "found_notified_at": None,
    }
    async with maker() as approve, maker() as matching:
        await FoundReportRepository(approve).get_for_update(found_id)
        await LostReportRepository(matching).get_for_update(lost_id)

        async def save_match():
            await MatchingRepository(matching).replace_for("lost", lost_id, [row])
            await matching.commit()

        results = await asyncio.wait_for(
            asyncio.gather(
                save_match(),
                LostReportRepository(approve).get_for_update(lost_id),
                return_exceptions=True,
            ),
            timeout=15,
        )
    assert [r for r in results if isinstance(r, Exception)] == []


@needs_db
async def test_same_row_still_locked_exclusively(env):
    maker, lost_id, _ = env
    async with maker() as first, maker() as second:
        await LostReportRepository(first).get_for_update(lost_id)
        await second.execute(text("SET LOCAL lock_timeout = '300ms'"))
        with pytest.raises(DBAPIError, match="lock timeout"):
            await LostReportRepository(second).get_for_update(lost_id)
