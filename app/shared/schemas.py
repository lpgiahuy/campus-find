from typing import Annotated, Any, Generic, List, Optional, TypeVar
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")

# Giới hạn trên của page để offset không vượt kiểu BIGINT của PostgreSQL.
MAX_PAGE = 1_000_000


def reject_nul(value: Any) -> Any:
    """Từ chối chuỗi chứa ký tự NUL vì PostgreSQL không lưu được ký tự này.

    Input:
        value (Any): Giá trị cần kiểm tra; giá trị không phải chuỗi được giữ nguyên.
    Output:
        Any: Chính giá trị đầu vào nếu hợp lệ.
    Raises:
        ValueError: Chuỗi chứa ký tự NUL.
    """
    # "\x00" là ký tự NUL: vô hình, mã số 0 (khác chữ số "0"). VD: "a\x00b" bị từ chối.
    if isinstance(value, str) and "\x00" in value:
        raise ValueError("Không được chứa ký tự NUL")
    return value


# Dùng cho từ khóa tìm kiếm trên query string (không đi qua BaseSchema).
SearchKeyword = Annotated[str, AfterValidator(reject_nul)]


class BaseSchema(BaseModel):
    """Base schema cho toàn bộ Pydantic models trong dự án."""

    model_config = ConfigDict(
        from_attributes=True, # đọc được từ thuộc tính object (model SQLAlchemy), không chỉ dict
        populate_by_name=True, # # trường có alias thì nhận cả tên trường lẫn alias
        str_strip_whitespace=True, # tự cắt khoảng trắng đầu/cuối của chuỗi
    )

    @field_validator("*")
    @classmethod
    def _reject_nul(cls, value: Any) -> Any:
        """Chặn ký tự NUL ở mọi trường chuỗi (xem reject_nul).

        Input:
            value (Any): Giá trị của trường.
        Output:
            Any: Giá trị ban đầu nếu hợp lệ.
        Raises:
            ValueError: Chuỗi chứa ký tự NUL.
        """
        return reject_nul(value)


class ErrorDetail(BaseModel):
    """Cấu trúc chi tiết lỗi trả về."""

    code: str = Field(..., description="Mã lỗi định danh (VD: NOT_FOUND, VALIDATION_ERROR)")
    message: str = Field(..., description="Thông báo lỗi thân thiện với người dùng")
    details: Optional[Any] = Field(None, description="Chi tiết lỗi bổ sung nếu có (danh sách trường sai, debug)") # không bắt buộc, mặc định None


class ApiResponse(BaseSchema, Generic[T]):
    """Chuẩn Response Envelope chung cho toàn bộ API trả về thành công."""

    success: bool = Field(default=True, description="Trạng thái thực thi")
    message: str = Field(default="Thành công", description="Thông điệp phản hồi")
    data: Optional[T] = Field(None, description="Dữ liệu chính của response")


class ApiErrorResponse(BaseSchema):
    """Chuẩn Response Envelope cho API khi gặp lỗi."""

    success: bool = Field(default=False, description="Luôn là False khi lỗi")
    error: ErrorDetail = Field(..., description="Thông tin chi tiết lỗi")

# Kế thừa BaseModel để Pydantic tự kiểm tra ràng buộc trong Field (ge, le) và áp giá trị mặc định
class PaginationParams(BaseModel):
    """Dependency query parameters cho phân trang dữ liệu."""

    page: int = Field(default=1, ge=1, le=MAX_PAGE, description="Số thứ tự trang (bắt đầu từ 1)")
    page_size: int = Field(default=20, ge=1, le=100, description="Số bản ghi trên mỗi trang (tối đa 100)")

    @property
    def offset(self) -> int:
        """Tính số bản ghi cần bỏ qua cho truy vấn phân trang.

        Input:
            Không có (dùng page và page_size của instance).
        Output:
            int: Giá trị offset = (page - 1) * page_size.
        """
        return (self.page - 1) * self.page_size

# BaseSchema: dùng cấu hình chung của schema dự án; Generic[T]: T là kiểu của từng phần tử trong items
class PaginatedData(BaseSchema, Generic[T]):
    """Dữ liệu phân trang đi kèm metadata."""

    items: List[T] = Field(default_factory=list, description="Danh sách các bản ghi trang hiện tại")
    total: int = Field(..., description="Tổng số bản ghi thỏa điều kiện")
    page: int = Field(..., description="Trang hiện tại")
    page_size: int = Field(..., description="Số bản ghi mỗi trang")
    total_pages: int = Field(..., description="Tổng số trang")


class PaginatedResponse(ApiResponse[PaginatedData[T]], Generic[T]):
    """Chuẩn Response hoàn chỉnh cho các API danh sách có phân trang."""

    pass
