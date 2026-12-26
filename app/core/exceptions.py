import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)


class AppException(Exception):
    """Lớp Exception cơ sở cho toàn bộ lỗi nghiệp vụ và ứng dụng."""

    def __init__(
        self,
        message: str = "Đã xảy ra lỗi máy chủ nội bộ",
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        code: str = "INTERNAL_SERVER_ERROR",
        details: Any | None = None,
    ):
        """Khởi tạo lỗi ứng dụng với thông điệp, HTTP status và mã lỗi.

        Input:
            message (str): Thông điệp lỗi hiển thị cho người dùng.
            status_code (int): Mã HTTP trả về, mặc định 500.
            code (str): Mã lỗi định danh, ví dụ "RESOURCE_NOT_FOUND".
            details (Any | None): Thông tin bổ sung (tùy chọn).
        Output:
            None.
        """
        super().__init__(message) # để str(exc) và log hiện thông điệp
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details


class NotFoundError(AppException):
    """Lỗi không tìm thấy tài nguyên (HTTP 404)."""

    def __init__(
        self, message: str = "Tài nguyên không tồn tại", details: Any | None = None
    ):
        """Khởi tạo lỗi 404 khi không tìm thấy tài nguyên.

        Input:
            message (str): Thông điệp lỗi.
            details (Any | None): Thông tin bổ sung (tùy chọn).
        Output:
            None.
        """
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            code="RESOURCE_NOT_FOUND",
            details=details,
        )


class UnauthorizedError(AppException):
    """Lỗi xác thực, chưa đăng nhập hoặc token không hợp lệ (HTTP 401)."""

    def __init__(
        self, message: str = "Yêu cầu xác thực tài khoản", details: Any | None = None
    ):
        """Khởi tạo lỗi 401 khi chưa đăng nhập hoặc token không hợp lệ.

        Input:
            message (str): Thông điệp lỗi.
            details (Any | None): Thông tin bổ sung (tùy chọn).
        Output:
            None.
        """
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="UNAUTHORIZED",
            details=details,
        )


class ForbiddenError(AppException):
    """Lỗi không có quyền truy cập / vi phạm RBAC hoặc Ownership (HTTP 403)."""

    def __init__(
        self,
        message: str = "Bạn không có quyền thực hiện hành động này",
        details: Any | None = None,
    ):
        """Khởi tạo lỗi 403 khi người dùng không có quyền thực hiện thao tác.

        Input:
            message (str): Thông điệp lỗi.
            details (Any | None): Thông tin bổ sung (tùy chọn).
        Output:
            None.
        """
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            code="FORBIDDEN",
            details=details,
        )


class ConflictError(AppException):
    """Lỗi xung đột dữ liệu (Email trùng, bàn giao trùng, trạng thái không hợp lệ) (HTTP 409)."""

    def __init__(
        self, message: str = "Dữ liệu bị xung đột", details: Any | None = None
    ):
        """Khởi tạo lỗi 409 khi dữ liệu bị xung đột (trùng lặp, sai trạng thái).

        Input:
            message (str): Thông điệp lỗi.
            details (Any | None): Thông tin bổ sung (tùy chọn).
        Output:
            None.
        """
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            code="RESOURCE_CONFLICT",
            details=details,
        )


class BusinessLogicError(AppException):
    """Lỗi vi phạm quy tắc nghiệp vụ hệ thống (HTTP 400)."""

    def __init__(
        self,
        message: str = "Yêu cầu vi phạm quy tắc nghiệp vụ",
        details: Any | None = None,
    ):
        """Khởi tạo lỗi 400 khi yêu cầu vi phạm quy tắc nghiệp vụ.

        Input:
            message (str): Thông điệp lỗi.
            details (Any | None): Thông tin bổ sung (tùy chọn).
        Output:
            None.
        """
        super().__init__(
            message=message,
            status_code=status.HTTP_400_BAD_REQUEST,
            code="BUSINESS_RULE_VIOLATION",
            details=details,
        )
# Ví dụ:
#   - Gửi yêu cầu nhận đồ cho tin do chính mình đăng
#   - Gắn tin mất đồ không phải của mình vào yêu cầu nhận
#   - Đồng ý chia sẻ liên hệ khi hồ sơ chưa có số điện thoại
#   - Chọn danh mục / địa điểm đã ngừng sử dụng
#   - Admin tự khóa tài khoản của mình hoặc khóa admin khác



# Đăng ký 4 handler lỗi cho app, mọi lỗi đều trả JSON {"success": false, "error": {code, message, details}}:
#   AppException : lỗi nghiệp vụ dự án tự raise (400, 401, 403, 404, 409)
#   RequestValidationError : client gửi sai kiểu / thiếu trường (422)
#   HTTPException: sai đường dẫn, sai method (404, 405...)
#   Exception: lỗi không lường trước, ghi log và trả 500
def register_exception_handlers(app: FastAPI) -> None:
    """Đăng ký các bộ xử lý ngoại lệ tập trung để mọi lỗi trả về cùng định dạng JSON.

    Input:
        app (FastAPI): Ứng dụng cần đăng ký handler.
    Output:
        None.
    """

    @app.exception_handler(AppException) # đăng ký: gặp AppException (hoặc class con) thì gọi hàm bên dưới
    async def app_exception_handler(_: Request, exc: AppException) -> JSONResponse:
        """Chuyển AppException (và lớp con) thành response lỗi chuẩn.

        Input:
            _ (Request): Request gây lỗi (không dùng).
            exc (AppException): Lỗi nghiệp vụ được ném ra.
        Output:
            JSONResponse: {"success": false, "error": {code, message, details}} với status của lỗi.
        """
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                },
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Chuẩn hóa lỗi validation của Pydantic/FastAPI thành response 422.

        Input:
            _ (Request): Request gây lỗi (không dùng).
            exc (RequestValidationError): Lỗi validation chứa danh sách trường sai.
        Output:
            JSONResponse: Response 422 với mã VALIDATION_ERROR và danh sách {field, message, type}.
        """
        # Chuẩn hóa lỗi validation từ Pydantic
        # Đầu vào exc.errors(): mỗi lỗi là một dict, ví dụ
        #   {"type": "missing", "loc": ("body", "email"), "msg": "Field required", "input": {...}}
        #   loc = đường đi tới chỗ sai: (nơi gửi, tên trường, ...)
        # Đầu ra: {"field": "body -> email", "message": "Field required", "type": "missing"}
        errors = []
        for err in exc.errors():
            loc = " -> ".join(str(item) for item in err.get("loc", []))
            errors.append(
                {
                    "field": loc,
                    "message": err.get("msg"),
                    "type": err.get("type"),
                }
            )

        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "success": False,
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Dữ liệu đầu vào không hợp lệ",
                    "details": errors,
                },
            },
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        """Chuyển HTTPException của Starlette thành response lỗi chuẩn, Việt hóa thông điệp mặc định.

        Input:
            _ (Request): Request gây lỗi (không dùng).
            exc (HTTPException): Lỗi HTTP (404, 405, 401, ...).
        Output:
            JSONResponse: Response với mã "HTTP_<status>" và thông điệp tiếng Việt.
        """
        message = exc.detail if isinstance(exc.detail, str) else "Yêu cầu không hợp lệ"
        if message == "Not Found":
            message = "Không tìm thấy đường dẫn hoặc tài nguyên yêu cầu"
        elif message == "Method Not Allowed":
            message = "Phương thức HTTP không được hỗ trợ"
        elif message == "Unauthorized":
            message = "Yêu cầu xác thực tài khoản"
        elif message == "Forbidden":
            message = "Bạn không có quyền truy cập tài nguyên này"
        elif message == "Bad Request":
            message = "Yêu cầu không hợp lệ"

        return JSONResponse(
            status_code=exc.status_code,
            headers=exc.headers,  # giữ lại header đi kèm lỗi (nếu có), không thì là None
            content={
                "success": False,
                "error": {
                    "code": f"HTTP_{exc.status_code}", # HTTPException không có code riêng nên ghép từ mã HTTP, vd "HTTP_404"
                    "message": message,
                    "details": exc.detail if not isinstance(exc.detail, str) else None, # chuỗi đã đưa vào message; chỉ giữ dict/list
                },
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        """Bắt mọi lỗi chưa được xử lý, ghi log và trả về 500 mà không lộ chi tiết nội bộ.

        Input:
            _ (Request): Request gây lỗi (không dùng).
            exc (Exception): Lỗi bất kỳ.
        Output:
            JSONResponse: Response 500 với mã INTERNAL_SERVER_ERROR.
        """
        logger.exception(f"Đã xảy ra lỗi hệ thống chưa được xử lý: {exc}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "Đã xảy ra lỗi máy chủ nội bộ. Vui lòng thử lại sau.",
                    "details": None,
                },
            },
        )
