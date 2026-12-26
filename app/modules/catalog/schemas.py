from abc import abstractmethod
from uuid import UUID

from pydantic import Field, field_validator

from app.shared.schemas import BaseSchema
from app.shared.utils import (
    normalize_vietnamese_text,
    reject_null,
    validate_vietnamese_title,
)


class _CatalogWrite(BaseSchema):
    """Validator dùng chung cho tạo / sửa danh mục và địa điểm; lớp con override nhãn và độ dài tên."""

    @classmethod
    @abstractmethod
    def _name_label(cls) -> str:
        """Nhãn của trường tên, dùng trong thông báo lỗi.

        Input:
            Không có.
        Output:
            str: Nhãn hiển thị.
        """

    @classmethod
    @abstractmethod
    def _name_max_length(cls) -> int:
        """Độ dài tối đa của tên.

        Input:
            Không có.
        Output:
            int: Số ký tự tối đa.
        """

    @field_validator("name", check_fields=False)
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Kiểm tra và chuẩn hóa tên (chữ tiếng Việt, số, ký tự phân cách cơ bản).

        Input:
            v (str): Tên người dùng nhập.
        Output:
            str: Tên đã chuẩn hóa.
        Raises:
            ValueError: Tên không hợp lệ.
        """
        return validate_vietnamese_title(
            v, field_name=cls._name_label(), min_len=2, max_len=cls._name_max_length()
        )

    @field_validator("description", check_fields=False)
    @classmethod
    def validate_desc(cls, v: str | None) -> str | None:
        """Chuẩn hóa mô tả (Unicode NFC, giữ xuống dòng); chuỗi rỗng thành None.

        Input:
            v (str | None): Mô tả người dùng nhập.
        Output:
            str | None: Mô tả đã chuẩn hóa, hoặc None.
        """
        if not v:
            return None
        cleaned = normalize_vietnamese_text(v, preserve_newlines=True)
        return cleaned or None


class _CategoryWrite(_CatalogWrite):
    """Cấu hình validator cho danh mục."""

    @classmethod
    def _name_label(cls) -> str:
        """Nhãn của trường tên.

        Input:
            Không có.
        Output:
            str: Nhãn hiển thị.
        """
        return "Tên danh mục"

    @classmethod
    def _name_max_length(cls) -> int:
        """Độ dài tối đa của tên.

        Input:
            Không có.
        Output:
            int: Số ký tự tối đa.
        """
        return 100


class _LocationWrite(_CatalogWrite):
    """Cấu hình validator cho địa điểm."""

    @classmethod
    def _name_label(cls) -> str:
        """Nhãn của trường tên.

        Input:
            Không có.
        Output:
            str: Nhãn hiển thị.
        """
        return "Tên địa điểm"

    @classmethod
    def _name_max_length(cls) -> int:
        """Độ dài tối đa của tên.

        Input:
            Không có.
        Output:
            int: Số ký tự tối đa.
        """
        return 150


class CategoryCreate(_CategoryWrite):
    """Schema tạo danh mục mới: tên (bắt buộc) và mô tả (tùy chọn)."""
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)


class CategoryUpdate(_CategoryWrite):
    """Schema cập nhật toàn bộ danh mục (PUT): tên, mô tả và trạng thái hoạt động."""
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool


class CategoryPatch(_CategoryWrite):
    """Schema cập nhật một phần danh mục (PATCH): chỉ các trường được gửi mới thay đổi."""
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None

    _not_null = field_validator("name", "is_active", mode="before")(reject_null)


class CategoryRead(BaseSchema):
    """Schema danh mục trả về cho client."""
    id: UUID
    name: str
    description: str | None = None
    is_active: bool


class LocationCreate(_LocationWrite):
    """Schema tạo địa điểm mới: tên (bắt buộc) và mô tả (tùy chọn)."""
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)


class LocationUpdate(_LocationWrite):
    """Schema cập nhật toàn bộ địa điểm (PUT): tên, mô tả và trạng thái hoạt động."""
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool


class LocationPatch(_LocationWrite):
    """Schema cập nhật một phần địa điểm (PATCH): chỉ các trường được gửi mới thay đổi."""
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None

    _not_null = field_validator("name", "is_active", mode="before")(reject_null)


class LocationRead(BaseSchema):
    """Schema địa điểm trả về cho client."""
    id: UUID
    name: str
    description: str | None = None
    is_active: bool
