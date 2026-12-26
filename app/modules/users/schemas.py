from datetime import datetime
from uuid import UUID

from pydantic import Field, field_validator

from app.shared.enums import UserRole
from app.shared.schemas import BaseSchema
from app.shared.utils import reject_null, validate_full_name


class UserRead(BaseSchema):
    """Schema thông tin người dùng trả về cho API users (không chứa hash mật khẩu)."""
    id: UUID
    email: str
    full_name: str
    role: UserRole
    contact_phone: str | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class UserStatusUpdate(BaseSchema):
    """Schema yêu cầu khóa/mở khóa tài khoản: trường is_active mới."""
    is_active: bool


class UserProfileUpdate(BaseSchema):
    """Schema cập nhật hồ sơ cá nhân: họ tên và số điện thoại, đều tùy chọn."""
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    contact_phone: str | None = Field(default=None, max_length=25)

    # Gửi full_name: null thì báo lỗi 422; không gửi thì giữ tên cũ (validator không chạy).
    # Tương đương đặt @field_validator lên hàm reject_null có sẵn; "before": chạy trước khi kiểm tra kiểu.
    _not_null = field_validator("full_name", mode="before")(reject_null)

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Kiểm tra và chuẩn hóa họ tên nếu được gửi lên.

        Input:
            v (str): Họ tên mới.
        Output:
            str: Họ tên đã chuẩn hóa.
        Raises:
            ValueError: Họ tên không hợp lệ.
        """
        return validate_full_name(v)

    @field_validator("contact_phone")
    @classmethod
    def clean_phone(cls, v: str | None) -> str | None:
        """Cắt khoảng trắng số điện thoại; chuỗi rỗng thành None.

        Input:
            v (str | None): Số điện thoại mới.
        Output:
            str | None: Số điện thoại đã làm sạch, hoặc None.
        """
        if v is None:
            return None
        cleaned = v.strip()
        return cleaned or None
