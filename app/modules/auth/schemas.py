"""Auth Pydantic Schemas."""
from datetime import datetime
from typing import Annotated, Optional
from uuid import UUID

from pydantic import ConfigDict, EmailStr, Field, StringConstraints, field_validator

from app.shared.enums import UserRole
from app.shared.schemas import BaseSchema
from app.shared.utils import validate_full_name

# Mật khẩu giữ nguyên khoảng trắng (BaseSchema mặc định strip mọi chuỗi).
Password = Annotated[str, StringConstraints(strip_whitespace=False, max_length=128)]
NewPassword = Annotated[str, StringConstraints(strip_whitespace=False, min_length=8, max_length=128)]


class RegisterRequest(BaseSchema):
    """Schema dữ liệu đăng ký tài khoản: email, mật khẩu (8-128 ký tự), họ tên, số điện thoại.

    Từ chối mọi trường lạ (ví dụ "role") để không ai tự đăng ký làm ADMIN.
    """
    # Từ chối field lạ như "role" để không ai tự đăng ký ADMIN.
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: NewPassword
    full_name: str = Field(..., min_length=1, max_length=150)
    contact_phone: Optional[str] = Field(None, max_length=25)

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Kiểm tra và chuẩn hóa họ tên (cùng quy tắc với PATCH /users/me).

        Input:
            v (str): Họ tên người dùng nhập.
        Output:
            str: Họ tên đã chuẩn hóa.
        Raises:
            ValueError: Họ tên không hợp lệ.
        """
        # Cùng quy tắc với PATCH /users/me.
        return validate_full_name(v)

    @field_validator("contact_phone")
    @classmethod
    def empty_phone_to_none(cls, v: Optional[str]) -> Optional[str]:
        """Đổi số điện thoại rỗng thành None để DB lưu NULL ("chưa có số điện thoại").

        Input:
            v (Optional[str]): Số điện thoại người dùng nhập.
        Output:
            Optional[str]: Số điện thoại, hoặc None nếu rỗng.
        """
        # Lưu NULL thay vì "" để các bước sau hiểu đúng là "chưa có số điện thoại".
        return v or None


class LoginRequest(BaseSchema):
    """Schema dữ liệu đăng nhập: email và mật khẩu (giữ nguyên khoảng trắng)."""
    email: EmailStr
    # Trùng mẫu "stringst" Swagger tự sinh cho register (min 8 ký tự) để thử nhanh register → login.
    password: Password = Field(..., examples=["stringst"])


class TokenData(BaseSchema):
    """Schema trả về sau khi đăng nhập: access token JWT và loại token (bearer)."""
    access_token: str
    token_type: str = "bearer"


class UserRead(BaseSchema):
    """Schema thông tin tài khoản trả về cho API auth (không chứa hash mật khẩu)."""
    id: UUID
    email: str
    full_name: str
    role: UserRole = Field(examples=["USER"])
    contact_phone: Optional[str]
    is_active: bool
    created_at: datetime
