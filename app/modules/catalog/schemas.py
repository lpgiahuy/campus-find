from uuid import UUID

from pydantic import Field, field_validator

from app.shared.schemas import BaseSchema
from app.shared.utils import normalize_vietnamese_text, validate_vietnamese_title


class CategoryCreate(BaseSchema):
    """Schema tạo danh mục mới: tên (bắt buộc) và mô tả (tùy chọn)."""
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Kiểm tra và chuẩn hóa tên danh mục (chữ tiếng Việt, số, ký tự phân cách cơ bản; 2-100 ký tự).

        Input:
            v (str): Tên người dùng nhập.
        Output:
            str: Tên đã chuẩn hóa.
        Raises:
            ValueError: Tên không hợp lệ.
        """
        return validate_vietnamese_title(
            v, field_name="Tên danh mục", min_len=2, max_len=100
        )

    @field_validator("description")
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


class CategoryUpdate(BaseSchema):
    """Schema cập nhật toàn bộ danh mục (PUT): tên, mô tả và trạng thái hoạt động."""
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Kiểm tra và chuẩn hóa tên danh mục (chữ tiếng Việt, số, ký tự phân cách cơ bản; 2-100 ký tự).

        Input:
            v (str): Tên người dùng nhập.
        Output:
            str: Tên đã chuẩn hóa.
        Raises:
            ValueError: Tên không hợp lệ.
        """
        return validate_vietnamese_title(
            v, field_name="Tên danh mục", min_len=2, max_len=100
        )

    @field_validator("description")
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


class CategoryPatch(BaseSchema):
    """Schema cập nhật một phần danh mục (PATCH): chỉ các trường được gửi mới thay đổi."""
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        """Kiểm tra và chuẩn hóa tên danh mục nếu được gửi lên.

        Input:
            v (str | None): Tên mới, hoặc None nếu không đổi.
        Output:
            str | None: Tên đã chuẩn hóa, hoặc None.
        Raises:
            ValueError: Tên không hợp lệ.
        """
        if v is None:
            return None
        return validate_vietnamese_title(
            v, field_name="Tên danh mục", min_len=2, max_len=100
        )

    @field_validator("description")
    @classmethod
    def validate_desc(cls, v: str | None) -> str | None:
        """Chuẩn hóa mô tả (Unicode NFC, giữ xuống dòng); chuỗi rỗng thành None.

        Input:
            v (str | None): Mô tả người dùng nhập.
        Output:
            str | None: Mô tả đã chuẩn hóa, hoặc None.
        """
        if v is None:
            return None
        cleaned = normalize_vietnamese_text(v, preserve_newlines=True)
        return cleaned or None


class CategoryRead(BaseSchema):
    """Schema danh mục trả về cho client."""
    id: UUID
    name: str
    description: str | None = None
    is_active: bool


class LocationCreate(BaseSchema):
    """Schema tạo địa điểm mới: tên (bắt buộc) và mô tả (tùy chọn)."""
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Kiểm tra và chuẩn hóa tên địa điểm (chữ tiếng Việt, số, ký tự phân cách cơ bản; 2-150 ký tự).

        Input:
            v (str): Tên người dùng nhập.
        Output:
            str: Tên đã chuẩn hóa.
        Raises:
            ValueError: Tên không hợp lệ.
        """
        return validate_vietnamese_title(
            v, field_name="Tên địa điểm", min_len=2, max_len=150
        )

    @field_validator("description")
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


class LocationUpdate(BaseSchema):
    """Schema cập nhật toàn bộ địa điểm (PUT): tên, mô tả và trạng thái hoạt động."""
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Kiểm tra và chuẩn hóa tên địa điểm (chữ tiếng Việt, số, ký tự phân cách cơ bản; 2-150 ký tự).

        Input:
            v (str): Tên người dùng nhập.
        Output:
            str: Tên đã chuẩn hóa.
        Raises:
            ValueError: Tên không hợp lệ.
        """
        return validate_vietnamese_title(
            v, field_name="Tên địa điểm", min_len=2, max_len=150
        )

    @field_validator("description")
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


class LocationPatch(BaseSchema):
    """Schema cập nhật một phần địa điểm (PATCH): chỉ các trường được gửi mới thay đổi."""
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=1000)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        """Kiểm tra và chuẩn hóa tên địa điểm nếu được gửi lên.

        Input:
            v (str | None): Tên mới, hoặc None nếu không đổi.
        Output:
            str | None: Tên đã chuẩn hóa, hoặc None.
        Raises:
            ValueError: Tên không hợp lệ.
        """
        if v is None:
            return None
        return validate_vietnamese_title(
            v, field_name="Tên địa điểm", min_len=2, max_len=150
        )

    @field_validator("description")
    @classmethod
    def validate_desc(cls, v: str | None) -> str | None:
        """Chuẩn hóa mô tả (Unicode NFC, giữ xuống dòng); chuỗi rỗng thành None.

        Input:
            v (str | None): Mô tả người dùng nhập.
        Output:
            str | None: Mô tả đã chuẩn hóa, hoặc None.
        """
        if v is None:
            return None
        cleaned = normalize_vietnamese_text(v, preserve_newlines=True)
        return cleaned or None


class LocationRead(BaseSchema):
    """Schema địa điểm trả về cho client."""
    id: UUID
    name: str
    description: str | None = None
    is_active: bool
