"""Chặn NUL trong chuỗi và giới hạn trên của page."""

import pytest
from pydantic import ValidationError

from app.modules.claims.schemas import ClaimReject
from app.shared.schemas import MAX_PAGE, BaseSchema, PaginationParams


class Sample(BaseSchema):
    name: str
    note: str | None = None
    count: int = 0


@pytest.mark.parametrize("data", [{"name": "a\x00b"}, {"name": "a", "note": "\x00"}])
def test_nul_is_rejected(data):
    with pytest.raises(ValidationError, match="NUL"):
        Sample(**data)


def test_real_request_schema_rejects_nul():
    with pytest.raises(ValidationError, match="NUL"):
        ClaimReject(review_note="Lý do không hợp lệ a\x00b")


def test_normal_text_is_kept():
    assert Sample(name=" Ví da\nđen ", count=2).name == "Ví da\nđen"


def test_page_upper_bound():
    assert PaginationParams(page=MAX_PAGE, page_size=100).offset < 2**63
    with pytest.raises(ValidationError):
        PaginationParams(page=MAX_PAGE + 1)
