from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import ConflictError
from app.modules.catalog.service import CategoryService


def _service_with_delete_error(sqlstate: str) -> CategoryService:
    """Service mà khi xóa thì DB báo lỗi có mã sqlstate cho trước."""
    db = AsyncMock()
    db.execute.return_value = SimpleNamespace(
        scalar_one_or_none=lambda: SimpleNamespace(is_active=True)
    )
    orig = Exception("db error")
    orig.sqlstate = sqlstate
    db.flush.side_effect = IntegrityError("DELETE", {}, orig)
    return CategoryService(db)


# 23503: PostgreSQL 17 trở xuống; 23001: từ PostgreSQL 18
@pytest.mark.parametrize("sqlstate", ["23503", "23001"])
async def test_delete_item_in_use_raises_conflict(sqlstate):
    with pytest.raises(ConflictError):
        await _service_with_delete_error(sqlstate).delete(uuid4())


async def test_delete_keeps_other_integrity_errors():
    with pytest.raises(IntegrityError):
        await _service_with_delete_error("23514").delete(uuid4())
