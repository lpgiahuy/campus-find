"""Reports Pydantic Schemas (Public & Private Schemas)."""
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BeforeValidator,
    ConfigDict,
    Field,
    field_validator,
)

from app.shared.enums import FoundReportStatus, LostReportStatus
from app.shared.schemas import BaseSchema
from app.shared.utils import normalize_vietnamese_text

NULL_NOT_ALLOWED = "Trường bắt buộc, không được để null"
# Đồng hồ máy client có thể chạy nhanh hơn server; chọn "vừa xong" không nên bị 422.
CLOCK_SKEW = timedelta(minutes=5)


def _not_null(v):
    """Validator chặn giá trị null cho trường bắt buộc (dùng khi sửa tin).

    Input:
        v: Giá trị đầu vào.
    Output:
        Giá trị v nguyên vẹn nếu khác None.
    Raises:
        ValueError: v là None.
    """
    if v is None:
        raise ValueError(NULL_NOT_ALLOWED)
    return v


def _not_in_future(v: datetime) -> datetime:
    """Validator chặn thời điểm ở tương lai (cho phép lệch đồng hồ CLOCK_SKEW).

    Input:
        v (datetime): Thời điểm mất/nhặt, có múi giờ.
    Output:
        datetime: Chính v nếu hợp lệ.
    Raises:
        ValueError: v muộn hơn hiện tại + CLOCK_SKEW.
    """
    if v > datetime.now(UTC) + CLOCK_SKEW:
        raise ValueError("Thời điểm không được ở tương lai")
    return v


# Thời điểm mất / nhặt: có múi giờ, không ở tương lai. Gửi null khi sửa → 422.
PastDatetime = Annotated[
    AwareDatetime, BeforeValidator(_not_null), AfterValidator(_not_in_future)
]


class _ReportWrite(BaseSchema):
    """Validator dùng chung cho tạo / sửa tin mất và tin nhặt."""

    # Từ chối field lạ (user_id, status...): chủ tin lấy từ token, trạng thái luôn bắt đầu OPEN.
    model_config = ConfigDict(extra="forbid")

    @field_validator("item_name", check_fields=False)
    @classmethod
    def clean_item_name(cls, v: str | None) -> str:
        """Chuẩn hóa tên đồ vật và chặn null.

        Input:
            v (str | None): Tên đồ vật.
        Output:
            str: Tên đã chuẩn hóa khoảng trắng và Unicode.
        Raises:
            ValueError: v là None.
        """
        if v is None:
            raise ValueError(NULL_NOT_ALLOWED)
        return normalize_vietnamese_text(v)

    @field_validator("category_id", "location_id", check_fields=False)
    @classmethod
    def ids_not_null(cls, v: UUID | None) -> UUID:
        """Chặn null cho category_id và location_id.

        Input:
            v (UUID | None): ID danh mục hoặc địa điểm.
        Output:
            UUID: Chính v nếu khác None.
        Raises:
            ValueError: v là None.
        """
        if v is None:
            raise ValueError(NULL_NOT_ALLOWED)
        return v

    @field_validator("location_detail", check_fields=False)
    @classmethod
    def clean_location_detail(cls, v: str | None) -> str | None:
        """Chuẩn hóa vị trí cụ thể thành một dòng; rỗng thành None, gửi null khi sửa là xóa giá trị.

        Input:
            v (str | None): Vị trí cụ thể, ví dụ "Phòng B1.12".
        Output:
            str | None: Chuỗi đã gộp khoảng trắng, hoặc None.
        """
        # Một dòng: gộp khoảng trắng; rỗng → NULL, gửi null khi sửa → xóa giá trị.
        if v is None:
            return None
        return normalize_vietnamese_text(v) or None

    @field_validator(
        "color",
        "description_public",
        "private_identifiers",
        "storage_note",
        check_fields=False,
    )
    @classmethod
    def blank_to_none(cls, v: str | None) -> str | None:
        """Chuẩn hóa các trường văn bản tự do (giữ xuống dòng); rỗng/chỉ khoảng trắng thành None.

        Áp dụng cho color, description_public, private_identifiers, storage_note.

        Input:
            v (str | None): Giá trị người dùng nhập.
        Output:
            str | None: Chuỗi đã chuẩn hóa, hoặc None.
        """
        # Chuỗi rỗng / chỉ khoảng trắng → NULL, gửi null khi sửa → xóa giá trị.
        if v is None:
            return None
        return normalize_vietnamese_text(v, preserve_newlines=True) or None


LOCATION_DETAIL_MAX = 200


class _ReportCreate(_ReportWrite):
    """Schema cơ sở khi tạo tin: tên đồ, danh mục, địa điểm, vị trí cụ thể, màu,
    mô tả công khai và đặc điểm nhận dạng riêng tư.
    """
    item_name: str = Field(min_length=1, max_length=200)
    category_id: UUID
    location_id: UUID
    # Vị trí cụ thể trong location_id, ví dụ "Phòng B1.12". Tin nhặt: riêng tư.
    location_detail: str | None = Field(default=None, max_length=LOCATION_DETAIL_MAX)
    color: str | None = Field(default=None, max_length=50)
    description_public: str | None = Field(default=None, max_length=2000)
    private_identifiers: str | None = Field(default=None, max_length=2000)


class LostReportCreate(_ReportCreate):
    """Schema tạo tin mất đồ: thêm thời điểm mất (có múi giờ, không ở tương lai)."""
    lost_at: PastDatetime


class FoundReportCreate(_ReportCreate):
    """Schema tạo tin nhặt được đồ: thêm thời điểm nhặt và ghi chú nơi cất giữ."""
    found_at: PastDatetime
    storage_note: str | None = Field(default=None, max_length=2000)


class _ReportPatch(_ReportWrite):
    """Schema cơ sở khi sửa tin: mọi trường đều tùy chọn, chỉ trường được gửi mới thay đổi."""
    item_name: str | None = Field(default=None, min_length=1, max_length=200)
    category_id: UUID | None = None
    location_id: UUID | None = None
    location_detail: str | None = Field(default=None, max_length=LOCATION_DETAIL_MAX)
    color: str | None = Field(default=None, max_length=50)
    description_public: str | None = Field(default=None, max_length=2000)
    private_identifiers: str | None = Field(default=None, max_length=2000)


class LostReportPatch(_ReportPatch):
    """Schema sửa tin mất đồ; lost_at bỏ trống là không sửa, gửi null sẽ bị 422."""
    # Cố ý không "| None": mặc định None = không sửa, còn gửi null lên phải 422.
    lost_at: PastDatetime = None


class FoundReportPatch(_ReportPatch):
    """Schema sửa tin nhặt được đồ; found_at bỏ trống là không sửa, gửi null sẽ bị 422."""
    found_at: PastDatetime = None  # như lost_at
    storage_note: str | None = Field(default=None, max_length=2000)


class _ReportPublic(BaseSchema):
    """Schema cơ sở các trường công khai của một tin, ai cũng xem được."""
    id: UUID
    user_id: UUID
    item_name: str
    category_id: UUID
    location_id: UUID
    color: str | None
    description_public: str | None
    created_at: datetime
    updated_at: datetime


class LostReportPublic(_ReportPublic):
    """Schema công khai của tin mất đồ, gồm cả vị trí cụ thể để người nhặt đối chiếu."""
    lost_at: datetime
    status: LostReportStatus
    # Công khai để người nhặt đối chiếu. Tin nhặt thì ngược lại: chỉ ở FoundReportPrivate.
    location_detail: str | None = None


class FoundReportPublic(_ReportPublic):
    """Schema công khai của tin nhặt được đồ (không có vị trí cụ thể, đặc điểm riêng tư)."""
    found_at: datetime
    status: FoundReportStatus


# Field riêng tư không có default: dữ liệu công khai không thể validate thành schema riêng tư.
class LostReportPrivate(LostReportPublic):
    """Schema tin mất đồ cho chủ tin/ADMIN: thêm đặc điểm nhận dạng riêng tư."""
    private_identifiers: str | None


class FoundReportPrivate(FoundReportPublic):
    """Schema tin nhặt được đồ cho chủ tin/ADMIN: thêm đặc điểm riêng tư, nơi cất giữ
    và vị trí cụ thể (dùng để kiểm tra người nhận đồ).
    """
    private_identifiers: str | None
    storage_note: str | None
    # Riêng tư: dùng để kiểm tra người nhận đồ, không lộ qua matching / claims.
    location_detail: str | None
